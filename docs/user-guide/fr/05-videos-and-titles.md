# 5. Vidéos et titres

Chaque vidéo du disque est un **titre**. Ce chapitre montre comment les ajouter, et comment régler ce que
le spectateur trouvera dans chacun : chapitres, bandes-son et sous-titres.

## Ajouter des vidéos

* **Accueil › Ajouter des vidéos** (aussi dans les onglets **Insertion** et **Titres**), puis choisissez
  un ou plusieurs fichiers.
* Ou faites glisser les fichiers depuis votre gestionnaire de fichiers et déposez-les sur la fenêtre.

BDStyler accepte les fichiers vidéo habituels : `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv`, et tout autre fichier que ffmpeg lit (choisissez **Tous les fichiers** dans la boîte
d'ouverture).

Si le projet vient d'un modèle, les vidéos remplissent d'abord ses **emplacements** (les titres qui
attendent une vidéo), dans l'ordre naturel de leurs noms de fichiers : `Épisode 2` vient avant
`Épisode 10`. Nommez vos fichiers dans l'ordre voulu, ou remplissez les emplacements un par un. Les
vidéos en trop deviennent de nouveaux titres, en fin de liste.

### Remplir ou remplacer une vidéo

* Double-cliquez sur un emplacement dans le volet de gauche, ou sélectionnez un titre et cliquez sur
  **Titres › Choisir la vidéo**.
* Pour un titre qui a déjà une vidéo, la même commande la remplace. Le titre garde son nom, ce qui le
  suit et les boutons qui y mènent.

### Retirer ce qui ne sert pas

* **Titres › Retirer les emplacements vides** retire chaque titre encore sans vidéo, et les boutons qui y
  menaient. Ce qui venait après est raccordé : dans une série de six épisodes dont vous avez rempli
  quatre, l'épisode 4 revient alors au menu au lieu d'enchaîner sur un épisode 5 vide.
* **Titres › Supprimer** supprime le titre sélectionné. Les boutons qui y menaient restent sans
  destination : leur action se lit **Lire un titre (introuvable)** dans le volet **Propriétés**, et ils ne
  feraient rien sur le disque. Donnez-leur une autre action, ou supprimez-les aussi.

## L'analyse d'une vidéo

Quand une vidéo est ajoutée, BDStyler la lit avec ffprobe : sa durée, son image, ses bandes-son, ses
sous-titres et ses chapitres. Le titre affiche alors l'un de ces symboles, dans le volet de gauche :

* **○ vidéo à choisir** : un emplacement d'un modèle, encore sans vidéo.
* **✓ conforme** : l'image et le son suivent déjà les règles du Blu-ray.
* **↻ à convertir** : la vidéo sera convertie à la fabrication du disque. C'est normal pour presque
  toutes les vidéos : les téléphones, les caméras et Internet utilisent d'autres formats que le Blu-ray.
* **✗ aucune piste vidéo** : le fichier ne contient pas d'image, un fichier de son par exemple.
* **? non analysé** : ffprobe n'a pas pu lire le fichier, ou ffmpeg est introuvable. Le titre est ajouté
  quand même, et la barre d'état dit ce qui n'a pas marché.

Survolez le titre pour lire le détail, ou utilisez **Titres › Rapport d'analyse** pour le rapport complet
de chaque piste. **Titres › Analyser à nouveau** relit le fichier, après que vous l'avez remplacé ou que
vous avez réparé ffmpeg.

## Le volet Titre

Sélectionnez un titre dans le volet de gauche : le volet de droite montre tout ce qui le concerne. Chaque
changement s'annule avec **Ctrl+Z**.

![Le volet Titre : le nom, le fichier et son analyse, ce qui se passe à la fin, les chapitres, et les pistes audio et de sous-titres](../../images/title-panel.png)

### Nom, fichier et analyse

* **Nom** : le nom du titre dans BDStyler (dans le volet de gauche, dans les actions des boutons). Le
  spectateur ne le voit jamais : ce qui apparaît à l'écran, c'est le texte des boutons.
* **Fichier** : la vidéo, avec **Choisir la vidéo…** (ou **Remplacer la vidéo…**).
* **Analyse** : le résultat de l'analyse, avec **Analyser à nouveau** et **Rapport…**.

### Lecture

* **À la fin** : ce que fait le lecteur quand le titre se termine :
  * **Retour au menu principal** (le choix habituel) ;
  * **Menu « … »** : un autre menu, comme le menu des chapitres ou celui des bonus ;
  * **Lire « … »** : un autre titre, pour enchaîner les épisodes ou les moments d'un mariage ;
  * **Arrêter la lecture**.
* **Vidéo** : comment l'image est traitée.
  * **Automatique (convertir si nécessaire)** : la vidéo est convertie au format Blu-ray. Gardez ce choix.
  * **Toujours ré-encoder** : aujourd'hui pareil qu'**Automatique** : l'image est toujours convertie.
  * **Copier sans ré-encoder (expérimental)** : une vidéo déjà au format Blu-ray (H.264, 1920 × 1080,
    23,976 images par seconde) est copiée telle quelle, sans aucune perte et bien plus vite. BDStyler la
    vérifie image par image ; si elle ne convient pas, elle est convertie malgré tout, avec un
    avertissement. Pour l'instant, une vidéo copiée n'a été lue que par un seul lecteur de salon :
    essayez un tel disque sur le vôtre.

### Chapitres

La liste des chapitres, chacun avec son instant de début et un nom facultatif. Les instants s'écrivent
`heures:minutes:secondes.millisecondes`, comme `00:05:30.000` pour cinq minutes et demie.

* Cliquez sur un instant ou un nom pour le changer.
* Tapez un instant dans le champ sous la liste et cliquez sur **Ajouter** ; champ vide, **Ajouter** place
  un chapitre après le dernier.
* **Supprimer** supprime le chapitre sélectionné.
* **Chapitrer** remplace tous les chapitres par un toutes les N minutes (choisissez N dans **Toutes
  les**).
* **Reprendre ceux du fichier** remet les chapitres que contient le fichier vidéo, s'il en a.

Deux chapitres ne peuvent pas commencer au même instant, ni après la fin de la vidéo : BDStyler refuse et
dit pourquoi. Faites commencer le premier chapitre à `00:00:00.000`, au début de la vidéo, comme les
lecteurs s'y attendent.

> [!NOTE]
> Un modèle dont le menu a des boutons de chapitres a besoin d'autant de chapitres. Quand vous lui donnez
> une vidéo sans chapitres, BDStyler répartit ce nombre de chapitres régulièrement sur la vidéo. Il ne
> remplace jamais les vrais chapitres d'une vidéo.

### Pistes audio

Une vidéo peut porter plusieurs bandes-son : des langues, un commentaire, une audiodescription. Le
tableau les liste toutes :

* **Gravée** : décochez une piste pour la laisser hors du disque. Au moins une piste reste.
* **Piste** et **Langue** : la langue est un code de trois lettres : `fre` (français), `eng` (anglais),
  `ger` (allemand), `spa` (espagnol), `ita` (italien), `und` (indéterminée)… Les lecteurs l'affichent
  dans leur menu audio. Corrigez-la si le fichier dit `und`.
* **Sur le disque** : le numéro qu'aura la piste sur le disque, et ce qu'elle devient : **copiée** telle
  quelle (une piste Dolby Digital qui suit les règles), ou **encodée** en Dolby Digital (AC-3), en 5.1
  ou en stéréo.
* Les flèches montent ou descendent une piste : la première piste est celle que le lecteur joue par
  défaut, et les numéros sont ceux qu'utilisent les boutons « Choisir la piste audio 2 ».

Une vidéo sans son reçoit une piste silencieuse : tout titre Blu-ray doit en avoir une.

### Sous-titres

Le tableau liste les sous-titres que contient la vidéo, et les fichiers de sous-titres que vous ajoutez.

* **Ajouter SRT…** ajoute un fichier de sous-titres au format SRT, le plus courant. Sa langue est devinée
  d'après son nom : `film.fr.srt` est en français, `film.en.srt` en anglais. Vérifiez-la dans la colonne
  **Langue**.
* **Retirer** retire le fichier SRT sélectionné (les pistes propres à la vidéo se décochent à la place).
* **Gravée**, **Langue**, **Sur le disque** et les flèches fonctionnent comme pour les pistes audio. Un
  disque contient au plus 32 pistes de sous-titres par titre.
* **Au lancement** : une piste à afficher dès le début du titre, par exemple les sous-titres français d'un
  film en anglais. Sans elle, le titre démarre sans sous-titres, et le spectateur les active avec la
  télécommande ou un bouton de menu.

Le texte des sous-titres est dessiné par BDStyler en images, la forme dont les lecteurs Blu-ray ont
besoin. Leur taille (petits, normaux ou grands) et leur couleur (blancs ou jaunes) se choisissent pour
tout le disque dans la boîte **Compiler le disque**. L'italique et le gras sont gardés, et une ligne peut
être placée en haut de l'image.

Certains sous-titres ne peuvent pas encore aller sur le disque : les sous-titres en images des DVD ou des
enregistrements de télévision, et les sous-titres Blu-ray faits pour une autre taille d'image. Le tableau
les marque **Non gravée**.

## Bon à savoir

* **Taille de l'image** : chaque titre est en Full HD, 1920 × 1080. Une vidéo plus petite est agrandie,
  une plus grande (4K) réduite, et une vidéo qui n'a pas la forme 16:9 reçoit des bandes noires, sans être
  déformée.
* **Cadence** : un disque BDStyler se lit à 23,976 images par seconde, la cadence du cinéma. Les vidéos
  filmées à 25, 30, 50 ou 60 images par seconde (la plupart des téléphones et des caméras) sont
  converties : des images sont répétées ou sautées, ce qui peut rendre certains mouvements un peu
  saccadés. Les vérifications de la boîte **Compiler le disque** le signalent pour chaque titre. Le
  [guide avancé](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) (en anglais)
  explique comment faire un disque à 25 ou 29,97 images par seconde.
* **Vidéos entrelacées** (anciens caméscopes, enregistrements de télévision) : elles sont converties sans
  retirer l'entrelacement : de fines rayures horizontales peuvent apparaître dans les mouvements.
  Désentrelacez-les d'abord dans un logiciel de montage.
* **Qualité** : la conversion garde au mieux la qualité de la vidéo ; elle ne peut pas en ajouter.

Suite : [Les menus](06-menus.md).
