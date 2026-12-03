"""Enveloppes autour des programmes et bibliothèques externes.

Principe : un module par outil, chacun construisant ses commandes de façon *pure* (testable
sans l'outil installé), importé à la demande, et rendant ses erreurs sous forme de
:class:`bdstyler.tasks.ToolError`. Aucun module d'ici n'importe Qt.

Modules écrits :

* ``runner``  — exécution annulable d'un processus : sortie standard ligne à ligne, fin de la sortie
  d'erreur, ``terminate`` puis ``kill`` ; indépendant de Qt (rappels Python).
* ``ffmpeg``  — lancement de ffmpeg suivi par ``-progress`` (fraction accomplie, échec expliqué).
* ``ffprobe`` — analyse d'un média → :class:`bdstyler.models.media.MediaInfo`.
* ``tools``   — où sont ffmpeg et ffprobe : dossier des préférences en tête du PATH, version.
* ``iso``     — fabrication de l'image ``.iso`` : interface ``IsoBackend`` et ``UdfkitBackend``
  (UDF 2.50 + métadonnées ; voir ``docs/BLURAY_MENUS.md`` §7 et ``docs/SPIKE_BDMVKIT.md``).

Modules prévus : vignettes vidéo ; ``tsmuxer`` (fichier ``.meta``, titres sans menu) si besoin.
"""
