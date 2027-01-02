# 5. Vidéos et titres

Chaque vidéo du disque est un **titre**. Ce chapitre montre comment les ajouter, et comment régler ce que
le spectateur trouvera dans chacun : chapitres, bandes-son et sous-titres. Un titre peut aussi être un
[diaporama de photos](#les-diaporamas-de-photos-expérimental).

## Ajouter des vidéos

* Cliquez sur **Ajouter vidéos** dans la barre d'outils (ou sur le bouton de l'en-tête **Titres & vidéos**,
  à gauche), puis choisissez un ou plusieurs fichiers.
* Ou faites glisser les fichiers depuis votre gestionnaire de fichiers et déposez-les sur la fenêtre.

BDStyler accepte les fichiers vidéo habituels : `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv`, et tout autre fichier que ffmpeg lit (choisissez **Tous les fichiers** dans la boîte
d'ouverture).

Si le projet vient d'un modèle, les vidéos remplissent d'abord ses **emplacements** (les titres qui
attendent une vidéo), dans l'ordre naturel de leurs noms de fichiers : `Épisode 2` vient avant
`Épisode 10`. Nommez vos fichiers dans l'ordre voulu, ou remplissez les emplacements un par un. Les
vidéos en trop deviennent de nouveaux titres, en fin de liste.

### Remplir ou remplacer une vidéo

* Double-cliquez sur un emplacement dans le volet de gauche, ou sélectionnez-le et cliquez sur **Choisir
  la vidéo…** dans l'onglet **Titre**, à droite (ou faites un clic droit sur l'emplacement).
* Pour un titre qui a déjà une vidéo, le bouton indique **Remplacer la vidéo…**. Le titre garde son nom,
  ce qui le suit et les boutons qui y mènent.

### Ajouter un emplacement vide

Pour un [modèle à vous](06-menus.md#enregistrer-vos-menus-comme-modèle) qui propose plus de titres que vous
n'avez de vidéos, ajoutez vous-même des **emplacements vides** : cliquez sur **Ajouter un emplacement
vide**, le bouton au carré en pointillés de l'en-tête **Titres & vidéos** (ou faites un clic droit sur cet
en-tête et choisissez-le). Un titre apparaît à la fin de la liste, nommé d'après son rang (**Vidéo 3** pour
le troisième) et suivi de **(à choisir)**. Renommez-le dans l'onglet **Titre**, puis donnez-lui sur votre
menu un bouton qui le lit ([Les boutons](07-buttons.md)) : aucun bouton n'y mène avant. Les vidéos ajoutées
ensuite remplissent d'abord les emplacements libres.

### Les noms des vidéos

Un texte, ou un bouton, peut **montrer le nom d'une vidéo** : renommer le titre le réécrit aussitôt. C'est
le cas du titre « Titre du film » et des boutons des vidéos des modèles de BDStyler. Pour un autre texte ou
bouton, choisissez la vidéo à **Nom de la vidéo**, dans l'onglet **Propriétés**. Écrire un autre texte à la
main détache la vidéo ; **Ctrl+Z** la rattache.

Les noms peuvent venir d'une **liste** : un fichier texte brut (pas un fichier RTF), un nom par ligne, dans
l'ordre des vidéos ; une ligne vide garde le nom de cette vidéo.

* **Nouveau projet** : sur la page **Nouveau**, cochez **Nommer les vidéos d'après une liste** et choisissez
  le fichier. BDStyler le retient : changez son contenu avant de créer le disque suivant.
* **Projet ouvert** : cliquez sur le bouton de la liste en haut de **Titres & vidéos** (ou faites un clic droit
  sur cet en-tête et choisissez **Nommer les vidéos d'après une liste…**). Les boutons qui portaient l'ancien
  nom d'une vidéo la suivent aussi, sauf ceux d'un menu pop-up que vous avez modifié à la main. **Ctrl+Z**
  annule le tout.
* En ligne de commande : [`bdstyler-cli new --names`](../../advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos).

### Retirer ce qui ne sert pas

* **Retirer les emplacements vides**, un bouton de l'en-tête **Titres & vidéos** qui s'affiche tant que
  certains sont vides, retire chaque titre encore sans vidéo, et les boutons qui y menaient, ainsi qu'une
  page de vidéos qui n'en a plus aucune (sauf si, sans elle, un menu ou une vidéo ne serait plus
  accessible) ; un bouton qui menait à une telle page et qui choisit aussi une piste audio ou de
  sous-titres reste, et mène au menu principal. Ce qui venait
  après est raccordé : un titre qui enchaînait sur un emplacement vide enchaîne sur la vidéo suivante qui
  reste, ou revient au menu, et une [suite de titres](07-buttons.md#lire-des-titres-à-la-suite) perd les
  emplacements vides. Dans une série de six épisodes dont vous avez rempli quatre, **Tout lire** lit alors
  ces quatre-là.
* **Supprimer**, dans le menu d'un clic droit sur un titre (ou la touche **Suppr**), supprime ce titre.
  Les boutons qui y menaient restent sans destination : leur action se lit **Lire un titre
  (introuvable)** dans l'onglet **Propriétés**, et ils ne feraient rien sur le disque. Donnez-leur une
  autre action, ou supprimez-les aussi. Une suite de titres le perd simplement. Si le titre démarrait le
  disque ([plus bas](#lecture)), le disque démarre de nouveau sur le menu principal.

## Les diaporamas de photos (expérimental)

Un titre peut aussi être un **diaporama** : vos photos, l'une après l'autre, avec de la musique si vous le
souhaitez. Nouveau dans la 2.11.0, **expérimental : jamais essayé sur une platine**.

### Faire un diaporama

* Faites un clic droit sur l'en-tête **Titres & vidéos**, à gauche (ou sur un endroit vide de sa liste),
  choisissez **Ajouter un diaporama…**, puis choisissez les photos. La commande est aussi dans la recherche de
  commande (**Alt+Q**, **⌥Q** sur un Mac) et, sur un Mac, dans le menu **Titres** ; la barre d'outils n'a pas
  de bouton pour elle.
* Le titre s'ajoute à la fin de la liste, sous le nom **Diaporama**. Les photos sont rangées selon le nom de
  leurs fichiers, `IMG_2` avant `IMG_10`.
* Un emplacement d'un modèle, un titre encore sans vidéo, peut à la place recevoir un diaporama : **Choisir des
  photos…**, dans son onglet **Titre** ou dans son menu du clic droit. Il garde son nom, ce qui se passe à sa
  fin et les boutons qui y mènent.

BDStyler accepte les images JPEG, PNG, WebP, BMP, TIFF et GIF (d'un GIF ou d'un PNG animé, la première image
seulement ; ni WebP animé, ni HEIC). Une photo prise avec l'appareil tenu debout est remise à l'endroit. Un
diaporama compte 999 photos au plus.

### Ses photos, leurs durées et sa musique

Sélectionnez le titre : l'onglet **Titre** liste ses photos dans **Photos**, avec leur vignette et la durée de
chacune.

* **Ajouter…** et **Retirer** ajoutent et retirent des photos ; les flèches **Monter** et **Descendre**, ou
  faire glisser une ligne, changent leur ordre. Les images que vous faites glisser depuis votre gestionnaire de
  fichiers se placent là où vous les déposez. Les touches **Suppr** (retirer), **Ctrl+↑** et **Ctrl+↓**
  (déplacer, **⌘** sur un Mac) et **Ctrl+A** (tout sélectionner) agissent dans la liste.
* **Durée** : le temps d'affichage de chaque photo sélectionnée, 5 secondes au départ, ses fondus compris.
  **Appliquer à toutes les photos** donne cette durée à toutes.
* **Transition** : **Fondu enchaîné** d'une photo à la suivante (par défaut), sur la **Durée du fondu**
  (1 seconde au départ, de 0,2 à 5), ou **Coupe franche**. Une photo reste au moins 1 seconde et au moins deux
  fois le fondu : BDStyler allonge les plus courtes, et le dit.
* **Ajustement** : **Contenir** (par défaut : la photo entière, avec des bandes noires autour si elle a une autre
  forme), **Remplir (rogner)** ou **Étirer**.
* **Musique** : **Choisir…** prend un fichier de son, répété jusqu'à la fin du diaporama puis éteint en fondu ;
  **Retirer** l'enlève. Sans musique, le diaporama est silencieux.

Chaque changement est une étape pour **Ctrl+Z**. Une photo introuvable ou illisible le dit dans sa ligne.

**Remplacer par une vidéo…**, dans l'onglet **Titre**, sous **Fichier**, refait du titre une vidéo : après
confirmation, cela retire les photos, leurs durées et la musique (**Ctrl+Z** les ramène). Un diaporama n'a pas
besoin d'analyse, et n'a ni réglage de vidéo, ni désentrelacement, ni pistes audio. Les fichiers de sous-titres
et le menu pop-up s'utilisent comme avec une vidéo.

### Sur le disque

* **Chaque photo est un chapitre** (**Photo 1**, **Photo 2**…) : les touches **Suivant** et **Précédent** de la
  télécommande passent ainsi d'une photo à l'autre. Vous pouvez renommer ces chapitres, mais pas en ajouter, en
  déplacer ni en supprimer.
* À la compilation, BDStyler fabrique d'abord la vidéo du diaporama, puis l'encode comme toute vidéo. Cela
  demande un peu de place en plus dans le dossier du disque pendant ce temps
  ([Fabriquer le disque](09-making-the-disc.md#compiler)).
* Les vérifications préviennent que le diaporama est expérimental, et arrêtent la compilation si une photo ou
  la musique est introuvable (rouvrez le projet pour chercher des fichiers introuvables dans un dossier). Une
  photo ou une musique illisible arrête la compilation quand BDStyler y arrive, avec un message qui dit
  laquelle.
* L'application **Android** montre un diaporama fait sur un ordinateur et le compile, mais ne peut ni en faire
  un ni changer ses photos ([sur Android](12-android.md)). Un [modèle](06-menus.md#enregistrer-vos-menus-comme-modèle)
  fait à partir du projet garde à sa place un emplacement vide pour une vidéo.

## L'analyse d'une vidéo

Quand une vidéo est ajoutée, BDStyler la lit avec ffprobe : sa durée, son image, ses bandes-son, ses
sous-titres et ses chapitres. Le résultat s'affiche comme un point de couleur devant le titre, dans le volet
de gauche, et en mots à côté d'**Analyse** dans l'onglet **Titre** :

* **○ vidéo à choisir** (point gris ; ambre pour l'emplacement à remplir ensuite) : un emplacement d'un
  modèle, encore sans vidéo.
* **✓ conforme** (point vert) : l'image et le son suivent déjà les règles du Blu-ray.
* **↻ à convertir** (point ambre) : la vidéo sera convertie à la fabrication du disque. C'est normal pour
  presque toutes les vidéos : les téléphones, les caméras et Internet utilisent d'autres formats que le
  Blu-ray.
* **⚠ copie forcée** (point ambre) : la vidéo est copiée sans ré-encodage bien qu'elle échoue aux
  vérifications d'une copie : vous avez coché **Forcer la copie** dans l'onglet **Titre**.
* **✗ aucune piste vidéo** (point rouge) : le fichier ne contient pas d'image, un fichier de son par
  exemple.
* **✗ copie forcée impossible** (point rouge) : le disque ne peut pas prendre cette vidéo telle quelle, la
  compilation s'arrêterait.
* **? non analysé** (point gris) : ffprobe n'a pas pu lire le fichier, ou ffmpeg est introuvable. Le titre
  est ajouté quand même, et la barre d'état dit ce qui n'a pas marché. Sans ffprobe (ffmpeg non installé,
  ou son dossier non indiqué), une boîte le dit et propose d'ouvrir les **Préférences**.

Le point est rond pour ✓ et ○ et a sa propre forme pour les autres, afin que la couleur ne soit pas
le seul signe : un losange pour ↻, un carré pour ⚠, un triangle pour ✗ et une barre courte pour ?.
Un titre marqué ↻, ⚠ ou ✗ le dit aussi en mots après son nom, quand le volet est assez large, et
l'infobulle de chaque titre le dit.
Survolez le titre pour lire le détail, ou cliquez sur **Rapport…** dans l'onglet **Titre** (**Rapport
d'analyse…** dans le menu du clic droit sur le titre) pour le rapport complet de chaque piste. Pour une
vidéo qui n'est pas à la cadence du disque, le rapport dit aussi ce qui est fait de ses images
(**Cadence : …**, juste sous la ligne de la vidéo), et pour une vidéo faite de demi-images, si elle sera
désentrelacée (**Désentrelacement : …**). **Analyser à nouveau** relit le fichier, après que vous l'avez
remplacé ou que vous avez réparé ffmpeg.

## L'onglet Titre

Sélectionnez un titre dans le volet de gauche : l'onglet **Titre** du volet Propriétés, à droite, montre
tout ce qui le concerne, en sections que vous pouvez replier. Chaque changement s'annule avec **Ctrl+Z**.

![L'onglet Titre : le nom, le fichier et son analyse, si le titre démarre le disque et ce qui se passe à sa fin, les chapitres, et les pistes audio et de sous-titres](../../images/fr/title-panel.webp)

### Nom, fichier et analyse

* **Nom** : le nom du titre dans BDStyler (dans le volet de gauche, dans les actions des boutons). Le
  spectateur ne le voit que dans les textes qui [le montrent](#les-noms-des-vidéos).
* **Fichier** : la vidéo, avec **Choisir la vidéo…** (ou **Remplacer la vidéo…**).
* **Analyse** : le résultat de l'analyse, avec **Analyser à nouveau** et **Rapport…**.

### Lecture

* **Lire au démarrage du disque** : le disque commence par ce titre, avant tout menu : une introduction
  que le menu suit, ou le film lui-même. Quand le titre se termine, le lecteur va où **À la fin** le dit
  (le menu principal, par défaut), et la touche **Top Menu** montre toujours le menu principal. Un seul
  titre à la fois démarre le disque : si vous cochez la case d'un autre titre, le départ passe à celui-là ;
  si vous décochez celle-ci, le disque démarre de nouveau sur le menu principal. La commande est aussi
  dans le menu du clic droit sur le titre, et le volet de gauche écrit **démarre le disque** sur le titre
  qui démarre le disque. BDStyler ne verrouille aucune touche de la télécommande pendant ce titre : selon
  le lecteur, le spectateur pourra peut-être le passer.
  **Un disque qui démarre par un titre n'a pas encore été essayé sur un lecteur** ; la simulation ne le
  joue pas non plus, puisqu'elle part du menu ouvert.
* **À la fin** : ce que fait le lecteur quand le titre se termine :
  * **Retour au menu principal** (le choix habituel) ;
  * **Menu « … »** : un autre menu, comme le menu des chapitres ou celui des bonus ;
  * **Lire « … »** : un autre titre, pour enchaîner les épisodes ou les moments d'un mariage (un bouton peut
    aussi lire plusieurs [titres à la suite](07-buttons.md#lire-des-titres-à-la-suite), sans changer ce que
    chaque titre fait à sa fin quand il est lu seul) ;
  * **Arrêter la lecture**.
* **Vidéo** : comment l'image est traitée.
  * **Automatique (convertir si nécessaire)** : la vidéo est convertie au format Blu-ray. Gardez ce choix.
  * **Toujours ré-encoder** : aujourd'hui pareil qu'**Automatique** : l'image est toujours convertie.
  * **Copier sans ré-encoder (expérimental)** : une vidéo déjà au format Blu-ray du disque est copiée
    telle quelle, sans aucune perte et bien plus vite. BDStyler la vérifie image par image ; si elle ne
    convient pas, elle est convertie malgré tout, avec un avertissement qui dit pourquoi. Depuis BDStyler
    1.3.0, les formats qui peuvent être copiés sont les vidéos H.264 qui sont :
    * **en 1920 × 1080, progressives, à 23,976** images par seconde ;
    * **en 1440 × 1080, progressives, à 23,976**, avec des pixels signalés 4:3 (l'image est montrée en
      16:9 : c'est ainsi qu'enregistrent certains caméscopes) ;
    * **en 1920 × 1080, entrelacées, à 25 ou 29,97** images par seconde, sur un disque à la même cadence
      (une vraie vidéo entrelacée : ses demi-images sont gardées telles que le fichier les a) ;
    * sur un **disque 720p** ([plus bas](#bon-à-savoir)), **en 1280 × 720, progressives**, à la cadence du
      disque (23,976, 50 ou 59,94).

    Une vidéo d'une autre taille, d'une autre cadence que celle du disque, ou d'un autre format que celui du
    disque (une vidéo 720p sur un disque 1080, ou l'inverse) est convertie ; il en va de même d'une vidéo à
    24 images par seconde, une cadence que la bibliothèque qui écrit le disque ne peut pas déclarer. Une
    vidéo codée en demi-images séparées (des images de trame, un codage que certaines caméras et certains
    enregistrements de télévision emploient) n'est pas reconnue non plus comme copiable. Des images entières
    signalées entrelacées (certaines caméras et certains fichiers de télévision, et ce que BDStyler écrit
    lui-même à 25 et 29,97) le sont : en 1920 × 1080 à 25 ou 29,97, BDStyler lit leur codage et copie la
    vidéo comme une vidéo entrelacée (un titre ajouté avec une version antérieure demande **Analyser à
    nouveau**). Un fichier de caméra ou de télévision peut ne pas suivre toutes les règles de la copie : les
    vérifications d'un titre disent laquelle lui manque. **Chaque format est expérimental** : une vidéo
    1080p à 23,976 copiée a été lue par deux lecteurs de salon, et **aucun autre format copié n'a encore été
    essayé sur un lecteur** : essayez un tel disque sur le vôtre. Pour un [disque sur
    DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental), une vidéo dont le débit moyen, ou le
    débit de crête qu'elle annonce, dépasse 16 Mbit/s ne convient pas non plus.

    Une vidéo qui échoue aux vérifications peut être copiée malgré tout : cochez **Forcer la copie (à vos
    risques)**, sous le réglage **Vidéo** (la case est disponible quand le titre est réglé sur **Copier sans
    ré-encoder**). Seul ce que le disque déclare compte encore : le H.264, la taille, le type de balayage et
    la cadence de l'un des formats ci-dessus (avec deux exceptions, hors norme, décrites plus bas). Le titre
    affiche alors **⚠ copie forcée** à côté d'**Analyse**, et, dans la liste **Titres & vidéos**, il a un
    point ambre et les mêmes mots après son nom. Si le disque ne peut pas prendre la vidéo telle quelle (une
    vidéo 720p sur un disque 1080, par exemple) ou si le titre demande qu'elle soit convertie (**Toujours
    désentrelacer**), le titre affiche **✗ copie forcée impossible** aux mêmes endroits, avec un point
    rouge, et l'infobulle de la liste dit pourquoi ; la compilation s'arrête dès le départ en disant
    pourquoi et que faire (quand la vidéo est au format d'un autre disque que le vôtre, le message nomme le
    disque à choisir dans la fenêtre de compilation : une vidéo 1280 × 720 à 50 images par seconde veut un
    disque 720p à 50) : aucune vidéo n'est encodée à la place de la copie. Il en va de même quand l'examen
    du clip copié trouve qu'il ne peut pas servir (chapitres sur la même image clé, première image qui ne
    peut pas devenir une image IDR). Sans la case, une vidéo que cet examen refuse est ré-encodée ; le
    rapport de la compilation le dit, et dit aussi quand cocher la case aurait gardé la copie. **Aucune
    copie forcée n'a été essayée sur une platine.**

    **1080p à 25 ou 29,97 images par seconde (expérimental, hors de la norme Blu-ray).** Beaucoup de
    caméras, de téléphones et de logiciels de montage écrivent du H.264 1920 × 1080 en images progressives à
    25 ou 29,97 images par seconde. Le Blu-ray n'a ces cadences qu'en 1080i : une telle vidéo est donc
    normalement convertie. Avec **Forcer la copie**, elle va telle quelle sur un disque **1080** à la même
    cadence (un Blu-ray ou un DVD) : choisissez cette cadence dans la fenêtre de compilation. Seuls les
    fichiers de ce titre la déclarent en 1080p ; les menus et les autres titres gardent le 1080i du disque.
    Une vidéo que son fichier demande de tourner est refusée. Les vérifications de la compilation le
    signalent. **Aucune platine n'a été essayée avec un tel disque, et la vôtre peut refuser de le lire** :
    essayez-en un sur un disque réinscriptible avant d'en graver plusieurs.

    **1080p à 50 ou 59,94 images par seconde (expérimental, hors de la norme Blu-ray).** Beaucoup de caméras
    enregistrent du H.264 1920 × 1080 progressif à 50 ou 59,94 images par seconde (souvent en fichiers
    `.MTS`). Le Blu-ray n'a pas de 1080p à ces cadences : une telle vidéo est donc normalement convertie.
    Avec **Forcer la copie**, elle va telle quelle sur un Blu-ray **1080** (pas sur un DVD), quelle que soit la cadence du
    disque. La vidéo doit être en H.264 (profil Main ou High, 4:2:0 sur 8 bits, niveau 4.2 au plus), en
    1920 × 1080, progressive, à une cadence constante de 50 ou 59,94 images par seconde (le 60 exact n'est
    pas possible). Elle ne doit pas non plus dépasser 40 Mbit/s de vidéo en moyenne (les fichiers de
    certains appareils en ont 50 et plus), ni être une vidéo que son fichier demande de tourner, comme celle
    d'un téléphone tenu à la verticale : une copie ne redresse pas les images. Dans un cas comme dans
    l'autre, la compilation s'arrête : laissez la case décochée et une telle vidéo est convertie. Seuls les
    fichiers de ce titre le déclarent ; les menus et les autres titres gardent le
    format et la cadence du disque. Les vérifications de la compilation le signalent, et le rapport du titre
    dit que c'est hors norme. **Aucune platine n'a été essayée avec un tel disque, et la vôtre peut refuser de le lire** :
    essayez-en un sur un disque réinscriptible (BD-RE) avant d'en graver plusieurs. Un disque 720p ne le
    prend pas.

    Une vidéo qui commence par une image I qui n'est pas une image IDR (un film coupé au milieu d'un
    groupe d'images, comme le laisse un outil qui coupe sans encoder) ne peut pas démarrer un disque telle
    quelle. Une copie forcée fait de cette première image une image IDR, sans rien ré-encoder : les
    numéros des images sont réécrits depuis la première jusqu'à la prochaine image IDR, c'est-à-dire, pour
    la plupart de ces films (coupés dans un encodage x264 en GOP ouverts), toute la vidéo ; les quelques
    images qui précèdent la première à l'écran, 16 au plus, sont retirées ; les autres images sont
    exactement celles de la source. Rien n'est décodé ni encodé, mais la vidéo est lue et écrite une fois
    de plus : comptez environ une minute pour 3 ou 4 Go de vidéo quand toute la vidéo est réécrite
    (plusieurs minutes pour un long métrage), bien moins quand une autre image IDR suit de près le début,
    et une dizaine de secondes de plus pour la vérification (le décodage de jusqu'à 15 secondes du
    résultat). Pendant qu'elle dure, l'opération demande dans le dossier de travail la place d'une copie
    de plus de la vidéo. Une note dit combien d'images ont été retirées et jusqu'où les numéros ont été
    réécrits. Quand c'est impossible (la plupart des vidéos en CAVLC, que x264 écrit avec cabac=0, des
    images codées en trames, ou une première image dont les jeux de paramètres manquent et qu'une seconde
    copie de la vidéo ne peut pas fournir), la compilation s'arrête et dit pourquoi. Sans la case, une
    telle vidéo est ré-encodée, comme avant. **Cela n'a pas non plus été essayé sur une platine.**
* **Désentrelacement** : ce qui est fait d'une vidéo filmée en demi-images (anciens caméscopes,
  enregistrements de télévision, DVD) quand elle est convertie.
  * **Automatique (selon l'analyse)** : la vidéo est désentrelacée si l'analyse dit qu'elle est
    entrelacée, et laissée telle quelle sinon. Gardez ce choix. Un film télécinéé (24 images par seconde
    étalées sur 29,97) n'est pas reconnu. Une vidéo faite d'images entières mais enregistrée comme si elle
    était entrelacée (certains caméscopes et fichiers de télévision font cela, le « PsF ») est
    désentrelacée aussi, pour rien : choisissez **Ne pas désentrelacer** pour elle.
  * **Ne pas désentrelacer** : la vidéo est convertie telle quelle ; une vidéo entrelacée garde de fines
    rayures horizontales dans les mouvements.
  * **Toujours désentrelacer** : pour un fichier que l'analyse dit progressif mais dont les images
    montrent ces rayures. Sur une vidéo vraiment progressive, l'image perd un peu de netteté verticale.
  * **1080i natif (expérimental)** : la vidéo est écrite en vrai 1080i, fait de demi-images (des trames).
    **Lu en partie sur un seul lecteur** (à 25 images par seconde, avec les demi-images d'une vidéo
    entrelacée gardées : le disque a démarré et le film a été lu, rien d'autre n'a été vérifié), et **pas
    encore essayé sur un lecteur** à 29,97 ni pour des demi-images fabriquées à partir d'une vidéo
    progressive : employez-le pour un disque d'essai, non pour un disque dont
    vous dépendez. Il ne marche que sur un disque **1080** à **25 ou 29,97 images par seconde** (un
    nouveau projet est un disque 1080 à 23,976 : changez-le avec **Cadence** dans la boîte **Compiler le
    disque**, voir [Fabriquer le disque](09-making-the-disc.md#encodage)), et dans l'un de deux cas. Une
    vidéo **entrelacée** déjà en 1920 × 1080, dans les couleurs 4:2:0 habituelles, à la même cadence que
    le disque (du 1080i à 25 sur un disque à 25, à 29,97 sur un disque à 29,97) garde ses demi-images au
    lieu d'être désentrelacée. Une vidéo **progressive** à deux fois la cadence du disque (50 images par
    seconde sur un disque à 25, 59,94 ou 60 sur un disque à 29,97) voit chacune de ses images devenir une
    demi-image, de sorte que tout son mouvement est gardé ; sans ce choix, la moitié de ses images serait
    perdue. Sinon, BDStyler fait comme en **Automatique** et les vérifications vous disent pourquoi (un
    disque 720p aussi, qui n'a aucune demi-image). Avec **Copier sans ré-encoder**, une vidéo entrelacée
    que la copie accepte (ci-dessus) est copiée avec ses demi-images, ce que ce choix demande ; une vidéo
    progressive qu'il faudrait tisser en demi-images ne peut pas être copiée, et est convertie. Le
    [guide avancé](../../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental)
    (en anglais) donne les détails.

  L'image montrée au-dessus des chapitres est désentrelacée, ou non, comme le ferait un encodage du titre.
  Une vidéo copiée sans ré-encodage ne passe par aucun filtre : elle n'est donc pas désentrelacée, et une
  vidéo entrelacée garde ses demi-images, quoi que montre l'image au-dessus des chapitres. Avec **Toujours
  désentrelacer**, BDStyler convertit la vidéo au lieu de la copier, et le dit (pour un titre dont la copie
  est forcée, la compilation s'arrête à la place).

### Menu pop-up

Un **menu pop-up** s'ouvre par-dessus le film pendant sa lecture : le spectateur appuie sur la touche
**Pop-up** de la télécommande, change la langue, les sous-titres ou le chapitre, et le film continue derrière
le menu pendant tout ce temps. Cela évite un détour par le menu principal. Chaque titre a le sien ; pendant
un titre qui n'en a pas, la touche ne fait rien.

> [!WARNING]
> **Les menus pop-up sont expérimentaux : ils ont été essayés sur très peu de lecteurs.** Des logiciels
> relisent les disques et y trouvent le menu que BDStyler a voulu, ce qui ne dit pas ce qu'en fait un lecteur
> de salon. Essayez un tel disque sur le vôtre, si possible sur un
> [disque réinscriptible](10-burning.md#quel-disque-acheter), avant d'en graver plusieurs.

* **Créer le menu pop-up** en fait un tout prêt et l'ouvre dans l'éditeur. C'est une barre sombre au bas de
  l'image, qui contient :
  * une ligne pour le **son**, si le titre a plus d'une piste audio sur le disque : un bouton par piste, qui
    porte le nom de sa langue ;
  * une ligne pour les **sous-titres**, si le titre en a sur le disque : **Aucun**, puis un bouton par piste ;
  * une ligne pour les **chapitres**, si le titre en a plus d'un : un bouton par chapitre, avec son numéro
    (les 60 premiers au plus) ;
  * une ligne pour les **vidéos**, si le disque en a d'autres : un bouton par vidéo, à son nom (coupé s'il
    est trop long) ;
  * **Menu principal**, si le disque a un menu, **Depuis le début**, qui relit le titre à partir de son
    début, et **Fermer**.

  Quand la place manque, les derniers chapitres ou les dernières vidéos n'ont pas de bouton.
* **Modifier le menu pop-up**, qui prend la place du premier bouton, ouvre le menu du titre dans l'éditeur. Il
  se modifie comme les autres : [Les menus](06-menus.md#le-menu-pop-up-dun-titre) dit ce qu'il a de
  différent, et [Les boutons](07-buttons.md#dans-le-menu-pop-up-dun-titre) ce que font ses boutons.
* **Refaire le menu pop-up** en met un nouveau, tout prêt, à sa place. Il sert rarement : tant que vous
  n'avez changé que les couleurs du menu, et le contour et l'ombre de ses libellés, il suit le titre de
  lui-même (ses pistes, ses chapitres, sa vidéo, et les autres vidéos du disque : ajoutées, retirées ou
  renommées). Un menu que vous avez changé autrement reste comme vous l'avez laissé : le refaire le met à
  jour, et ce que vous y avez changé est perdu (**Ctrl+Z** le fait revenir).
* **Retirer le menu pop-up** l'enlève du titre, une fois que vous avez confirmé.

Le menu du clic droit sur un titre, dans le volet de gauche, crée, modifie et retire lui aussi son menu
pop-up, et la ligne d'un titre qui en a un dit **menu pop-up**.

Beaucoup de télécommandes n'ont qu'une touche pour les deux menus (**TOP MENU / POP-UP MENU**). Pendant un
titre qui a un menu pop-up, cette touche l'ouvre et ne va pas au menu principal : c'est pourquoi celui qui est
tout prêt a un bouton **Menu principal**. Si vous dessinez le vôtre, gardez un tel bouton.

Un menu pop-up a la taille des images du disque. Une vidéo **copiée** dans une autre taille (1440 × 1080 :
voir **Vidéo**, plus haut) garde la sienne, et un lecteur peut alors ne pas montrer le menu ; les
vérifications le disent. Remettez **Vidéo** sur **Automatique** pour ce titre.

### Chapitres

La liste des chapitres, chacun avec son instant de début et un nom facultatif. Les instants s'écrivent
`heures:minutes:secondes.millisecondes`, comme `00:05:30.000` pour cinq minutes et demie.

* Cliquez sur un instant ou un nom pour le changer.
* Tapez un instant dans le champ sous la liste et cliquez sur **Ajouter** ; champ vide, **Ajouter** place
  un chapitre après le dernier.
* **Supprimer**, le bouton à la corbeille, supprime le chapitre sélectionné.
* Au clavier, les flèches passent d'une cellule à l'autre, ici comme dans les tableaux des pistes plus bas,
  et **Tab** quitte le tableau (pendant que vous tapez dans une cellule, **Tab** passe à la suivante).

Pour faire les chapitres d'un seul coup, dépliez **Créer automatiquement**, sous ce champ :

* **Chapitrer** remplace tous les chapitres par un toutes les N minutes (choisissez N dans **Toutes
  les**).
* **Reprendre ceux du fichier** remet les chapitres que contient le fichier vidéo, s'il en a.
* **Importer un fichier de chapitres…** remplace tous les chapitres par ceux d'un fichier fait ailleurs
  ([plus bas](#fichiers-de-chapitres)).
* **Détecter** cherche dans la vidéo elle-même des images noires, des silences ou des changements de scène
  et remplace tous les chapitres par ceux qu'il trouve
  ([plus bas](#détecter-les-chapitres-daprès-limage-et-le-son)).

Deux chapitres ne peuvent pas commencer au même instant, ni après la fin de la vidéo : BDStyler refuse et
dit pourquoi. Faites commencer le premier chapitre à `00:00:00.000`, au début de la vidéo, comme les
lecteurs s'y attendent.

Sous la liste, **Générer le menu de chapitres…** (depuis la 2.2.0) fabrique les pages d'un menu avec un bouton
pour chaque chapitre, et des boutons **Précédent**, **Suivant** et **Retour** entre les pages, pour que vous
n'ayez pas à placer les boutons un par un quand un titre a beaucoup de chapitres. Il demande combien de colonnes
et de lignes a une page (3 sur 2 pour commencer, 5 sur 4 au plus), vers quel menu **Retour** ramène (ou aucun :
voir juste après), et, à titre d'expérience, si chaque bouton montre une image de la vidéo (depuis la 2.8.0, avec le
nom du chapitre [séparé de l'image](07-buttons.md#le-texte-séparé-de-limage) si vous le voulez) ; les pages sont
ajoutées après votre dernier menu, en une seule étape pour **Ctrl+Z**, avec l'aspect de votre menu principal (une
[vidéo derrière lui](06-menus.md#une-vidéo-derrière-un-menu) comprise). **Avec un Retour, rien ne mène encore à
elles** : ajoutez un bouton **Aller à un menu** vers la première page, dans le menu où
vous la voulez ([Les boutons](07-buttons.md)). Le bouton demande une vidéo qui a au moins deux chapitres ; des pages
avec **Retour** demandent aussi un projet qui a un menu. Quand vous changez ensuite les chapitres, le même bouton
devient **Mettre à jour le menu de chapitres** : il ajoute ou retire les boutons et les pages dont les chapitres ont
besoin, et laisse en paix ce que vous avez changé dans les pages. Les vérifications avant la compilation avertissent
quand les pages ne sont plus à jour, et la même commande se trouve dans le menu du clic droit du titre, dans la
recherche de commande et, sur un Mac, dans le menu **Titres** de la barre de menus. Ces pages n'ont pas encore été
essayées sur un lecteur ([Les menus](06-menus.md#gérer-les-menus) dit ce qu'elles sont, et que faire d'elles).

**Des pages de chapitres comme menu du disque.** Sur un ordinateur, la liste **Retour mène à** propose aussi
**Aucun : les pages sont le menu du disque** (déjà choisi quand votre menu principal est une page d'un menu de
chapitres). Prenez-le quand le disque n'a pas besoin d'un autre menu : les pages n'ont alors pas de **Retour**, la
première devient le menu principal, et il n'y a aucun bouton à placer. Faites de même pour d'autres titres et leurs
pages forment une seule suite, dans l'ordre des titres : **Suivant**, sur la dernière page d'un titre, mène à la
première page du titre qui suit, et **Précédent** en revient. Un titre qui a peu de chapitres fait une seule page ;
elle n'a de **Précédent** ou de **Suivant** que si d'autres titres font partie de la suite. Un menu principal vide, comme celui
d'un nouveau projet, est retiré ; un menu qui contient quelque chose reste, mais plus rien n'y mène. Un titre qui a
déjà des pages de chapitres propose plutôt **Mettre à jour le menu de chapitres**, qui garde leur **Retour** :
supprimez ces pages, refaites-les comme ci-dessus, et seulement ensuite supprimez votre ancien menu principal, dont
les nouvelles pages copient l'allure. Si le réglage **À la fin** d'un titre, ou un bouton d'un menu gardé, menait à
l'un des menus supprimés, choisissez à nouveau sa destination : les vérifications de **Compiler le disque** le
signalent.

#### Fichiers de chapitres

Une vidéo qui n'a pas ses propres chapitres (la plupart des fichiers `.ts`, par exemple) peut recevoir ceux d'un
fichier écrit par un autre programme, sans être réencapsulée. BDStyler lit ces formes, quel que soit le nom du
fichier :

* le texte simple d'OGM, de mkvmerge et de mkvextract (`CHAPTER01=00:05:30.000`, puis `CHAPTER01NAME=…`) ;
* les chapitres XML de Matroska (MKVToolNix) ;
* le texte de métadonnées de ffmpeg (`;FFMETADATA1`, puis `[CHAPTER]`) ;
* un instant par ligne, `HH:MM:SS.mmm` ou `M:SS`, suivi ou non d'un nom ;
* un **numéro d'image** par ligne, compté à partir de 0, suivi ou non d'un nom : il devient un instant selon la
  cadence de la vidéo, qui doit donc être constante.

Les chapitres du fichier remplacent ceux du titre, en une étape pour **Ctrl+Z**. Un instant après la fin de la
vidéo est laissé de côté, comme un deuxième chapitre au même instant ; le message dit combien. Un fichier
inutilisable ne change rien, et le message dit pourquoi, avec le numéro de ligne quand une ligne d'une liste,
d'un texte OGM ou des métadonnées de ffmpeg n'est pas comprise, ou qu'une ligne de XML est mal formée. En
ligne de commande, `bdstyler-cli new` a l'option `--chapters VIDÉO=FICHIER`.

#### Placer les chapitres sur l'image

Au-dessus de la liste, le volet montre **l'image de la vidéo** à un instant donné, pour que vous puissiez
placer un chapitre là où une scène commence au lieu de deviner son instant.

* Faites glisser le curseur sous l'image, ou cliquez dessus et servez-vous des touches : **←** et **→**
  avancent d'une image, **Maj + ←** et **Maj + →** d'une seconde, **Page précédente** et **Page
  suivante** de dix secondes, **Ctrl + Page précédente** et **Ctrl + Page suivante** d'une minute,
  **Début** et **Fin** vont à la première et à la dernière image. Les boutons **−10 s** et **+10 s** de
  part et d'autre du curseur font la même chose pour dix secondes, et **−1 s**, **‹**, **›** et **+1 s**
  en dessous pour une seconde et une image.
* L'instant entre les boutons est celui de l'image montrée, sous la même forme que dans la liste. C'est
  toujours l'instant d'une image : à 23,976 images par seconde, aucune image ne commence à
  `00:00:20.000`, donc s'y rendre montre l'image de `00:00:20.020`. **Ajouter**, avec un instant tapé dans
  le champ, ajoute toujours exactement l'instant que vous avez tapé.
* Une marque sur le curseur montre chaque chapitre ; le chapitre sélectionné a une marque plus forte.
* **Ajouter ici** ajoute un chapitre à l'instant montré, et **Déplacer ici** y déplace le chapitre
  sélectionné. Chacun est une étape pour **Ctrl+Z**. Les refus habituels s'appliquent : on ne peut pas
  ajouter un chapitre là où un autre commence.
* Sélectionner un chapitre dans la liste montre son image, et cliquer sur le chapitre déjà sélectionné
  aussi, pour y revenir après avoir regardé ailleurs. Taper un instant dans le champ sous la liste, ou
  changer un instant dans la liste, fait de même.

L'image est celle de **votre fichier vidéo**. Quand le disque est fabriqué, l'encodeur commence un chapitre
sur une image clé, la première image à l'instant du chapitre ou après lui ; un changement de cadence peut
décaler cette image d'un cran. Pour une vidéo **copiée sans ré-encodage**, chaque chapitre se déplace sur
l'image clé la plus proche de la vidéo elle-même, qui peut être une autre image que celle montrée (deux
chapitres qui tombent sur la même image clé font que BDStyler encode la vidéo au lieu de la copier) ; une
note sous l'image le dit.

Quand aucune image ne peut être montrée, un message prend sa place et dit pourquoi : le titre est
l'emplacement d'un modèle qui attend encore sa vidéo, la vidéo n'a pas encore été analysée, le fichier
est introuvable, ou ffmpeg n'a pas pu lire une image. Les chapitres peuvent toujours être tapés comme
avant.

> [!NOTE]
> Un modèle dont le menu a des boutons de chapitres a besoin d'autant de chapitres. Quand vous lui donnez
> une vidéo sans chapitres, BDStyler répartit ce nombre de chapitres régulièrement sur la vidéo. Il ne
> remplace jamais les vrais chapitres d'une vidéo.

#### Détecter les chapitres d'après l'image et le son

**Détecter** cherche, dans la vidéo elle-même, les endroits où une séquence se termine, au lieu de la
découper en parties égales : l'image noire d'un fondu, le silence entre deux émissions, le passage d'une
scène à une autre. Il convient à un enregistrement de télévision, où les coupures publicitaires sont
quelques images noires et un moment de silence, et à un film découpé en séquences par des fondus. Il est
dans **Créer automatiquement**, sous **Reprendre ceux du fichier**, avec trois réglages :

* **Méthode**
  * **Images noires** : un chapitre là où une image noire se termine. Les fondus entre séquences et, le
    plus souvent, les coupures d'un enregistrement.
  * **Silences** : un chapitre là où un silence se termine. Il écoute la première bande-son du titre qui
    va sur le disque (cochée dans **Pistes audio**), celle que le lecteur joue par défaut.
  * **Noir et silence** : un chapitre seulement là où une image noire et un silence se produisent
    ensemble, au moment où le premier des deux s'arrête. C'est ce qui trouve le moins d'endroits, et
    ceux où une coupure est la plus probable : une coupure d'enregistrement est le plus souvent noire et
    silencieuse à la fois. Une coupure seulement noire, ou seulement silencieuse, est manquée.
  * **Changements de scène** : un chapitre à chaque coupe de l'image. Un film en a un très grand nombre :
    c'est la méthode la plus bruyante, les chapitres sont des coupes arbitraires et non des séquences, et
    l'écart minimum fait le tri.
* **Écart minimum** : de 0,5 à 240 minutes, 2 minutes au départ. De plusieurs endroits plus proches que
  cet écart, BDStyler garde le premier. Le dernier chapitre n'est jamais plus court que l'écart non plus :
  une vidéo de 10 minutes avec un écart de 2 minutes n'a pas de chapitre après la minute 8. Une détection
  ne fait jamais plus de 999 chapitres : au-delà, BDStyler augmente l'écart.
* **Sensibilité** : **Basse**, **Normale** ou **Haute**. Plus elle est élevée, plus une image noire ou un
  silence peut être court tout en comptant, et moins il a besoin d'être sombre ou calme. **Normale** est
  le réglage avec lequel BDStyler a été vérifié.

Cliquez sur **Détecter**. Une fenêtre montre l'avancement pendant que BDStyler lit toute la vidéo, et
**Annuler** l'arrête : rien ne change. Cela prend du temps. Pour deux heures de vidéo 1080p, comptez
6 à 7 minutes environ, une extrapolation d'une mesure faite sur deux minutes de H.264 sur quatre cœurs de
processeur ; un ordinateur plus lent, une vidéo 4K ou du HEVC prennent plus longtemps. Une recherche de
silences ne lit que le son, et va bien plus vite.

Quand elle se termine, la nouvelle liste **remplace** l'ancienne en une seule étape. Le premier chapitre
est à `00:00:00.000`, et les chapitres s'appellent « Chapitre 1 », « Chapitre 2 »… Un chapitre est placé
là où l'image noire ou le silence **se termine**, puisque la séquence commence quand il s'arrête. Le
message sous le tableau donne le nombre, par exemple « 3 chapitres détectés. » (le premier compris).
**Ctrl+Z** ramène la liste précédente, avec les noms que vous aviez tapés, que la nouvelle liste ne
garde pas. Travaillez ensuite dessus comme sur n'importe quelle liste : **Déplacer ici** met un chapitre
sur la bonne image, **Supprimer** en retire un, et les noms se changent.

* Si un bouton d'un menu mène à un chapitre que la nouvelle liste n'a pas, le message ajoute « des
  boutons mènent au chapitre 12, la vidéo n'en a que 3 ». Les vérifications bloquent alors la
  compilation tant que le titre n'a pas assez de chapitres ou que le bouton ne mène pas ailleurs.
* Si rien n'est trouvé, le message dit « Aucune coupure trouvée : les chapitres n'ont pas changé. Essayez
  une autre méthode, une sensibilité plus haute ou un écart plus court. »
* **Détecter** a besoin d'une vidéo analysée et encore là où le projet la place. Sinon le bouton est grisé
  et son infobulle dit pourquoi (un emplacement qui attend encore sa vidéo, une vidéo non analysée, un
  fichier sans vidéo) ; si le fichier a disparu depuis, le message sous le tableau le dit quand vous
  cliquez.
* **Silences** et **Noir et silence** ont besoin d'une piste audio dans le fichier.
* Une vidéo qui **change en cours de route**, par la taille de son image ou la disposition de son son
  (deux enregistrements mis bout à bout, un film en 5.1 et ses publicités en stéréo), est lue jusqu'au
  bout : ce qui est trouvé avant et après le changement est gardé, et une image noire ou un silence qui
  traverse le changement compte une fois (de même pour deux qui sont séparés de moins d'une seconde). Deux
  choses sont manquées : une coupe de l'image à l'instant exact où la taille change, et une image noire ou
  un silence que le changement coupe en deux parties toutes deux plus courtes que la durée minimale de la
  sensibilité ([guide avancé](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle),
  en anglais).
* Il lance ffmpeg, qui doit donc être installé ([Installer ffmpeg](02-installing.md#installer-ffmpeg)).
  Une version de ffmpeg qui n'a pas le filtre d'une méthode dit lequel dans le message (« Ce “ffmpeg” ne
  sait pas faire cette détection : le filtre “scdet” lui manque. »).
* Un échec s'affiche en rouge sous le tableau. Quand il cite le long chemin d'un fichier, le message
  passe à la ligne dans l'onglet, et le pointer montre le texte entier.

Les réglages ont été vérifiés sur des vidéos d'essai faites pour cela, non sur une collection
d'enregistrements réels. Une image noire ou un silence d'une fraction de seconde est manqué en
**Normale** et peut demander **Haute** ; un enregistrement avec des bandes noires autour de l'image, ou
du bruit, peut demander un autre niveau. **Basse** et **Haute** sont des points de départ. L'image
au-dessus de la liste montre chaque chapitre : regardez-les avant de continuer. Le
[guide avancé](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound)
(en anglais) donne les valeurs derrière chaque niveau.

Pour une vidéo **copiée sans ré-encodage**, chaque chapitre se déplace sur l'image clé la plus proche,
comme pour les chapitres tapés. Les chapitres détectés sont éloignés d'au moins 30 secondes (le plus
petit **Écart minimum**) et une vidéo qui peut être copiée a une image clé au moins chaque seconde : en
pratique, ils ne tombent donc pas sur la même. Les chapitres que vous tapez, ou ajoutez avec **Ajouter
ici**, peuvent être plus proches que cela : si deux d'entre eux tombent sur la même image clé, BDStyler
encode la vidéo au lieu de la copier.

### Pistes audio

Une vidéo peut porter plusieurs bandes-son : des langues, un commentaire, une audiodescription. Le
tableau les liste toutes :

* **La case** au début d'une ligne : décochez-la pour laisser la piste hors du disque. Au moins une piste
  reste.
* **Piste** et **Langue** : la langue est un code de trois lettres : `fre` (français), `eng` (anglais),
  `ger` (allemand), `spa` (espagnol), `ita` (italien), `und` (indéterminée)… Les lecteurs l'affichent
  dans leur menu audio. Corrigez-la si le fichier dit `und`.
* **Disque** : le numéro qu'aura la piste sur le disque, et ce qu'elle devient : **copiée** telle
  quelle (une piste Dolby Digital qui suit les règles), ou **encodée** en Dolby Digital (AC-3), en 5.1
  ou en stéréo.
* Les flèches montent ou descendent une piste : la première piste est celle que le lecteur joue par
  défaut, et les numéros sont ceux qu'utilisent les boutons « Choisir la piste audio 2 ». Un bouton peut aussi
  choisir un son par sa [langue](07-buttons.md#choisir-par-la-langue) : chaque titre joue alors sa première
  piste dans cette langue.
* **Son de la piste sélectionnée**, sous le tableau : ce que le disque fait du son de la piste que vous
  avez sélectionnée (voir ci-dessous).

Une vidéo sans son reçoit une piste silencieuse : tout titre Blu-ray doit en avoir une. Un disque
contient au plus 32 pistes audio par titre : les pistes cochées au-delà de la trente-deuxième sont
laissées de côté.

#### Le son d'une piste : converti, ou l'original

Par défaut, BDStyler fait ce qu'il a toujours fait : une piste Dolby Digital (AC-3) qui suit les règles
est copiée telle quelle, et tout autre son (DTS, TrueHD, FLAC, AAC…) est **converti en AC-3**, en 5.1 à
partir de six canaux et en stéréo en dessous. Le réglage **Débit AC-3** de la
[boîte Compiler le disque](09-making-the-disc.md#encodage) fixe la place que prend cette conversion. Rien
ne change sur un disque que vous avez déjà fait.

La liste **Son de la piste sélectionnée** a deux entrées :

* **Convertie en AC-3 si besoin** (le choix par défaut) : ce qui est décrit ci-dessus.
* **Son d'origine (expérimental)** : BDStyler garde le son tel que le fichier l'a, quand le format
  Blu-ray le permet :
  * une piste **DTS** (DTS, DTS-ES, DTS-HD High Resolution, DTS-HD Master Audio) est **copiée** telle
    quelle ;
  * une piste **TrueHD** (Dolby Atmos compris) est **copiée** telle quelle, avec un **cœur AC-3** que
    BDStyler fabrique à partir d'elle et lui ajoute : les platines et les amplis qui ne lisent pas le TrueHD
    lisent ce cœur ;
  * une autre piste **sans perte** (FLAC, ALAC, PCM) est écrite en **LPCM**, le son non compressé du
    Blu-ray, avec les canaux, la fréquence d'échantillonnage et la profondeur (16 ou 24 bits) du fichier ;
  * une piste Dolby Digital reste copiée, comme elle l'est par défaut.

  Un son que le format Blu-ray ne peut pas porter tel quel (mono, 44,1 kHz, E-AC-3, AAC, une piste LPCM 7.1
  en 24 bits, une piste DTS Express ou DTS 96/24…) est converti en AC-3 malgré tout. La raison est écrite
  en orange sous la liste, et dans l'infobulle de la cellule **Disque** de la piste. Sur un
  [disque sur DVD](09-making-the-disc.md#disques-avchd-sur-dvd-expérimental) (AVCHD, depuis la 2.6.0), une
  piste DTS est elle aussi convertie en AC-3, et une piste sans perte est écrite en LPCM à 48 kHz au plus.

**Ce choix est expérimental.** Un seul lecteur Blu-ray a lu un disque fait avec lui (un Panasonic
DP-UB150, avec une piste DTS 5.1 et une piste LPCM 5.1, le son envoyé à un téléviseur), et le DTS-HD
Master Audio n'a même pas pu être essayé là où BDStyler est construit ; la copie du TrueHD n'a été
essayée sur aucune platine. Faites d'abord un **disque réinscriptible** ou un dossier, et lisez-le sur votre propre lecteur avant de graver un disque que vous
voulez garder. Trois choses à savoir :

* **Ces pistes prennent beaucoup de place.** Une piste DTS prend 1,5 Mbit/s, une piste LPCM 5.1 en
  24 bits et 48 kHz environ 7 Mbit/s, une piste DTS-HD Master Audio jusqu'à 24,5 Mbit/s, et une piste TrueHD,
  avec son cœur, jusqu'à environ 20,5 Mbit/s. Ce que prend un son, l'image ne l'a pas : le film est encodé à un
  débit plus bas, et BDStyler vous avertit quand l'image tombe sous le plancher d'un bon résultat. La place d'une
  piste DTS-HD Master Audio ou TrueHD est estimée par le haut, si bien que la jauge de taille peut dire **ne tient
  pas** pour un disque qui tiendrait.
* **Un son copié n'est pas complété par du silence.** Un son encodé est coupé ou complété à la durée du
  film ; une copie n'est pas touchée. Si le son est plus court que l'image, il s'arrête avant la fin.
* La colonne **Disque** le dit en quelques mots, car le volet est étroit : *1 · DTS-HD MA* pour une
  copie DTS, *3 · LPCM 5.1* pour un son sans perte écrit en LPCM. Ce que la cellule laisse de côté (la
  disposition d'une piste DTS, la profondeur et la fréquence d'une piste LPCM) est dans son **infobulle** :
  pointez la cellule.

Le choix se fait piste par piste, et **Annuler** le reprend comme tout autre changement. Il est gardé dans
le projet, et **Analyser à nouveau** le garde tant que les pistes du titre sont encore dans le fichier.

#### Le volume du disque

Depuis la 1.3.0, la [boîte Compiler le disque](09-making-the-disc.md#encodage) a une case, **Normaliser
le volume (EBU R128, -23 LUFS)**, décochée par défaut. Cochée, tout son que BDStyler **encode** (les
pistes converties de vos films et la musique des menus) est amené au même niveau, -23 LUFS, le niveau que
l'EBU R128 recommande pour un programme. Le **LUFS** est une unité de sonie : la force avec laquelle un son
semble sonner, ce qu'un indicateur de crête ne dit pas. Ce que la case fait au tableau des pistes :

* Une piste **convertie** en AC-3 est normalisée comme la musique des menus : rien ne change pour elle
  dans le tableau.
* Une piste Dolby Digital (AC-3) qui suit les règles serait **copiée** telle quelle, et une copie ne peut
  pas être réglée : la case cochée, elle est **encodée à nouveau**, et sa cellule **Disque** dit le
  son qu'elle devient (« AC-3 5.1 ») là où elle disait « copiée ». L'infobulle de la cellule dit pourquoi,
  et les vérifications nomment la piste, le débit auquel elle est encodée et la petite perte de qualité.
* Un son **gardé tel quel** (le son d'origine d'une piste, expérimental : une piste DTS ou TrueHD, ou une piste sans
  perte écrite en LPCM ; une piste Dolby Digital que vous avez choisi de garder) n'est **jamais touché** :
  il reste au niveau de son fichier, le disque n'est donc pas uniforme pour lui. L'infobulle de sa cellule
  et les vérifications le disent.

Ce que BDStyler ne peut savoir qu'une fois un son mesuré (trop faible, ou aux crêtes trop vives pour
atteindre le niveau, ou silencieux et impossible à mesurer) est dit **pendant la compilation**, parmi les
avertissements de son journal, et non dans les vérifications qui la précèdent ; un son qui ne peut pas
être mesuré ne reçoit aucun gain, et une piste AC-3 que la case encode à nouveau reste encodée à nouveau.

Le niveau a été vérifié par une mesure logicielle, à environ 1 LU près, et **n'a pas encore été essayé
sur un lecteur**. [Détails](../../advanced-guide/02-video-and-audio.md#loudness-normalization) (en
anglais).

### Sous-titres

Le tableau liste les sous-titres que contient la vidéo, et les fichiers de sous-titres que vous ajoutez.

* **Ajouter…** ajoute des fichiers de sous-titres : SRT, ASS, SSA (SubStation Alpha) et WebVTT, reconnus à
  la fin de leur nom (`.srt`, `.ass`, `.ssa`, `.vtt`, en capitales aussi). Leur langue est devinée d'après
  le nom : `film.fr.srt` est en français, `film.en.vtt` en anglais. Vérifiez-la dans la colonne
  **Langue**. D'un fichier ASS ou SSA, BDStyler garde le texte, l'italique, le gras et le souligné, ainsi que
  la place d'une ligne, en haut, au milieu ou en bas ; les couleurs, les polices et les positions du
  fichier ne sont pas dessinées, et la compilation le dit, sauf si vous cochez **Garder les styles
  (expérimental)** pour la piste (voir plus bas). Les calques du fichier ne sont pas dessinés, sauf dans un
  cas : une ligne qu'une ligne d'un calque supérieur répète (même texte, mêmes instants, la copie qui
  donne une ombre à un texte) n'est montrée qu'une fois. Un fichier WebVTT garde lui aussi son texte,
  son italique, son gras et son souligné, et chaque ligne est en bas : ses réglages `line`, `position` et
  `align` ne sont pas lus.
* **Retirer** retire le fichier de sous-titres sélectionné (les pistes propres à la vidéo se décochent à
  la place).
* Les cases, **Langue**, **Disque** et les flèches fonctionnent comme pour les pistes audio. Un
  disque contient au plus 32 pistes de sous-titres par titre.
* **Au lancement** : une piste à afficher dès le début du titre, par exemple les sous-titres français d'un
  film en anglais. Sans elle, le titre démarre sans sous-titres, et le spectateur les active avec la
  télécommande ou un bouton de menu.

Le texte des sous-titres est dessiné par BDStyler en images, la forme dont les lecteurs Blu-ray ont
besoin. Leur taille (petits, normaux ou grands) et leur couleur (blancs ou jaunes) se choisissent pour
tout le disque dans la boîte **Compiler le disque**, avec leur contour, leur marge, un fond derrière eux
(expérimental) et leur police. L'italique et le gras sont gardés, et une ligne peut être placée en haut de
l'image.

Une piste peut aussi avoir **son propre aspect** (depuis la 1.5.0) : sélectionnez-la dans le tableau, et
sous le tableau **Réglages de la piste sélectionnée** a deux listes, **Couleur** et **Taille**, dont la
première entrée, **Comme le disque**, est ce que toute piste a tant qu'on ne lui en donne pas une autre.
Chaque choix est une étape pour **Ctrl+Z**, et la colonne **Disque** le dit sous le numéro de la
piste (*2 · rendue / jaune, grande*). C'est fait pour un film dont les sous-titres d'une langue sont, par
exemple, jaunes et ceux d'une autre blancs. Seule une piste que BDStyler dessine à partir d'un texte (un
fichier de sous-titres, une piste texte de la vidéo) peut en avoir un : une piste PGS copiée d'une vidéo
Blu-ray, et une piste en images convertie d'un DVD ou d'un enregistrement de télévision (voir plus bas),
gardent les images qu'elles ont, et la liste le dit. Le contour, la marge, le fond et la police restent
ceux du disque. Comme le reste de l'aspect, cela n'a pas encore été essayé sur un lecteur.

Une piste qui n'est pas en phase avec l'image peut être décalée dans le temps (depuis la 1.5.0) : sous le
même intitulé, **Décalage** déplace toute la piste, en millisecondes. Un nombre positif retarde les
sous-titres, un nombre négatif les avance ; les flèches le changent de 100 ms et tout nombre entier, jusqu'à
une heure dans un sens ou dans l'autre, peut être saisi. Il vaut pour toute piste qui va sur le disque, une
piste PGS copiée de la vidéo aussi (ses écrans sont déplacés, ses images ne sont pas touchées). Ce que le
décalage pousse avant le début de la vidéo ou après sa fin n'est pas gravé, et la compilation dit combien
d'écrans cela fait : un sous-titre texte qui n'est que partiellement avant le début commence au début,
alors qu'un écran PGS copié qui commencerait avant lui est laissé de côté en entier. Un écran que le
décalage laisse avec moins de 0,2 s dans la vidéo n'est pas montré, comme pour tout sous-titre. La colonne
**Disque** ne le dit pas (son infobulle le dit). Chaque changement est une étape pour **Ctrl+Z**, et des
changements consécutifs de la même piste n'en font qu'une. Le décalage n'a pas encore été essayé sur un
lecteur.

**Piste forcée (expérimental, depuis la 1.5.0).** Sous le décalage, la case **Piste forcée (expérimental)**
marque chaque sous-titre de la piste comme un sous-titre *forcé*, celui qui doit s'afficher même quand le
spectateur a coupé les sous-titres, comme les répliques en langue étrangère d'un film. BDStyler la coche
pour vous quand une piste texte ou en images (DVD, enregistrement de télévision) de la vidéo est marquée
comme forcée, et quand on ajoute un fichier de sous-titres dont le nom a le mot **forced** après son titre
(`film.forced.fr.srt`, `film.fr.forced.srt`, `film.forced.pt-BR.srt` : `The.Forced.Hand.fr.srt` n'est pas
forcé, *Forced* fait partie de son titre). Elle n'est pas proposée pour une piste PGS copiée d'une vidéo
Blu-ray, qui garde les indicateurs qu'elle a ; l'onglet le dit, et la compilation aussi. Chaque changement
est une étape pour **Ctrl+Z**. **Aucune platine n'a été essayée avec cette case, et BDStyler ne sait pas si
l'une d'elles montre une piste forcée quand les sous-titres sont coupés** : cela dépend de la piste de
sous-titres que la platine garde sélectionnée, ce que BDStyler ne choisit pas, et seule une piste choisie
**Au lancement** est sûre d'être montrée ([Compatibilité et limites](../../advanced-guide/10-compatibility-and-limits.md), en anglais).

**Garder les styles d'une piste ASS ou SSA (expérimental, depuis la 1.5.0).** Sous la case forcée,
**Garder les styles (expérimental)** vaut pour une piste venue d'un fichier ASS ou SSA, ou d'une piste ASS
ou SSA de la vidéo : elle est dessinée **avec les couleurs et aux endroits que dit son script** au lieu de
l'aspect du disque. Sont gardés : la couleur de chaque style et de chaque balise de couleur du texte
(plusieurs couleurs dans une ligne fonctionnent), l'alignement, les marges et les points `\pos`, ramenés de
la taille de l'image du script à l'image du disque (1920 × 1080 ou 1280 × 720) ; un texte n'est jamais plus
près d'un bord que les marges du disque (la zone sûre des titres et, avec un fond, son remplissage). Les
lettres sont opaques, le contour reste noir (un texte noir ou très foncé s'y perd donc), et la liste
**Couleur** est désactivée pour la piste, avec une phrase qui dit pourquoi (sa liste **Taille** compte
toujours). Ne sont pas gardés : la transparence, les couleurs du contour et de l'ombre, les polices et les
tailles, les déplacements, les fondus, le karaoké, les dessins, la rotation et la mise à l'échelle. Une
ligne en haut et une en bas montrées ensemble sont dessinées comme une seule image ; des lignes d'un même
alignement que le script place vraiment à part sont dessinées l'une sur l'autre si elles se rencontrent
(un lecteur d'ASS les écarterait). La compilation dit ce qui est gardé et ce qui ne l'est pas, une fois
pour chaque film ; une piste qui n'est ni ASS ni SSA n'a rien à garder (la case est désactivée). Chaque
changement est une étape pour **Ctrl+Z**. **Aucune platine n'a été essayée avec cette case** (les images
emploient une palette à elles pour chaque écran, jusqu'à 254 couleurs), et une piste qui ne la demande pas
est écrite comme avant
([guide avancé, sous-titres](../../advanced-guide/03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental), en anglais).

**Sous-titres en images de DVD et d'enregistrements de télévision (expérimental, depuis la 1.5.0).** Une
vidéo qui vient d'un DVD (ses sous-titres sont des images, le *VobSub* des fichiers Matroska et des
fichiers DVD) ou d'un enregistrement de télévision (les sous-titres *DVB*) a des pistes que BDStyler
**convertit au format Blu-ray** quand il compile le disque : elles sont cochées comme les autres, et la
colonne **Disque** dit *3 · convertie*. Les images sont mises à l'échelle de l'image de la vidéo, de
sorte qu'elles restent où elles étaient, et gardent les couleurs qu'elles ont. C'est **expérimental** :
aucune platine n'a lu une telle piste (des images agrandies depuis 480 ou 576 lignes, avec plusieurs
couleurs chacune, sont plus grandes que les images d'un texte), et la conversion de BDStyler a été essayée
sur des flux faits par les encodeurs d'ffmpeg, **pas sur de vrais DVD ou enregistrements**, qui peuvent
différer (sous-images forcées, plusieurs régions, sous-images sans fin). La compilation relit la vidéo une
fois de plus pour elles, ce qui est plus long sur un gros fichier.
[Détails](../../advanced-guide/03-subtitles.md#picture-subtitles-dvd-dvb) (en anglais).

Certains sous-titres ne peuvent pas aller sur le disque : les sous-titres XSUB des fichiers DivX, tout autre
format en images, un fichier qui n'est pas un fichier de sous-titres (SRT, ASS, SSA ou WebVTT), et les
sous-titres Blu-ray faits pour une autre taille d'image. Le tableau les marque **ignorée**, et son
infobulle dit pourquoi.

## Bon à savoir

* **Taille de l'image** : chaque titre est en Full HD, 1920 × 1080, sauf si vous choisissez un disque
  **720p** avec **Format vidéo** dans la boîte **Compiler le disque** (1280 × 720, voir plus bas). Une
  vidéo plus petite est agrandie, une plus grande (4K) réduite, et une vidéo qui n'a pas la forme 16:9
  reçoit des bandes noires, sans être déformée.
* **Cadence** : un disque BDStyler a une seule cadence pour tous ses titres, 23,976 images par seconde (la
  cadence du cinéma), sauf si vous choisissez 25 ou 29,97 avec **Cadence** dans la boîte **Compiler le
  disque** ([Fabriquer le disque](09-making-the-disc.md#encodage)), qui propose aussi la cadence qui
  convient à vos vidéos. Une exception : une vidéo 1080p à 50 ou 59,94 dont la copie est forcée sur un Blu-ray, hors de la
  norme, garde sa propre cadence (voir [Lecture](#lecture)). Sur un disque **720p**, les cadences sont
  23,976, 50 et 59,94 à la place (voir
  plus bas). Les vidéos filmées à une autre cadence (la plupart des téléphones et des caméras filment à 25,
  30, 50 ou 60 images par seconde) sont converties : des images sont répétées ou sautées, ce qui peut
  rendre certains mouvements un peu saccadés. La vitesse ne change pas, et le son, les chapitres et les
  sous-titres restent en place. Les vérifications de la boîte le signalent pour chaque titre, avec ce qui
  est perdu (par exemple « images sautées à raison de 1 par seconde (une sur 24) » pour une vidéo à 25
  images par seconde sur un disque à 23,976), et le rapport du titre aussi (**Cadence : …**, juste sous la
  ligne de la vidéo). Une vidéo à exactement deux fois la cadence du disque (50 sur un disque à 25, 60 sur
  un disque à 29,97) perd simplement une image sur deux, régulièrement (si son analyse a été faite par une
  version antérieure à la 1.3.0, les vérifications disent à la place que le choix est laissé au
  convertisseur et peut être irrégulier, et demandent d'employer **Analyser à nouveau**). Le
  [guide avancé](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) (en anglais) donne
  les détails.
* **Disques 720p (expérimental)** : **Format vidéo** dans la boîte **Compiler le disque**
  ([Fabriquer le disque](09-making-the-disc.md#encodage)) peut faire du disque un disque en 1280 × 720,
  progressif, à 23,976, 50 ou 59,94 images par seconde. **Un lecteur a lu un tel disque en partie, à 50 images
  par seconde seulement** (le disque a démarré et le film a été lu avec ses sous-titres, rien d'autre n'a
  été vérifié) ; le 23,976 et le 59,94 ne sont **pas encore essayés sur un lecteur** : gardez le 1080 pour
  un disque dont vous dépendez. Vos vidéos sont mises à l'échelle en
  1280 × 720, et une vidéo à 25 ou 29,97 passe à 50 ou 59,94 avec chaque image montrée deux fois, pour que
  rien ne soit sauté. Il n'y a pas de 1080i natif sur un tel disque, et une vidéo ne peut être copiée sans
  ré-encodage que si elle est déjà en 1280 × 720, progressive, à la cadence du disque ([Copier sans
  ré-encoder](#lecture), expérimental aussi). Choisir le format convertit aussi les **menus** (voir [Les
  menus](06-menus.md)). Le
  [guide avancé](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (en anglais) donne
  les détails.
* **Vidéos entrelacées** (anciens caméscopes, enregistrements de télévision) : elles sont désentrelacées
  pendant leur conversion, quand l'analyse les reconnaît ; le choix **Désentrelacement** du titre
  ([ci-dessus](#lecture)) peut l'empêcher ou le forcer. Un projet fait avant BDStyler 1.3.0 qui contient
  une telle vidéo donne maintenant un résultat différent (sans les rayures) : choisissez **Ne pas
  désentrelacer** pour retrouver l'ancienne image. Le
  [guide avancé](../../advanced-guide/02-video-and-audio.md#interlaced-videos) (en anglais) donne les
  détails.
* **Qualité** : la conversion garde au mieux la qualité de la vidéo ; elle ne peut pas en ajouter.

Suite : [Les menus](06-menus.md).
