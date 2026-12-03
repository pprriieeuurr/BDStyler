"""Logique métier, indépendante de l'interface graphique.

Modules disponibles :

* :mod:`bdstyler.core.chapters`     — timecodes ``HH:MM:SS.mmm`` et chapitrage automatique.
* :mod:`bdstyler.core.navigation`   — calcul automatique des voisins directionnels des boutons.
* :mod:`bdstyler.core.project_io`   — lecture / écriture des fichiers ``.bdstyler`` (JSON).
* :mod:`bdstyler.core.locations`    — chemins relatifs au projet, projet déplacé, fichiers perdus.
* :mod:`bdstyler.core.settings`     — préférences (dossier de ffmpeg, projets récents).
* :mod:`bdstyler.core.media_import` — analyse ffprobe d'une vidéo → titre (pistes, chapitres,
  conformité), rapports d'analyse.
* :mod:`bdstyler.core.pipeline`     — compilation : vérifier, préparer, exécuter, nettoyer.

La conformité Blu-ray des médias vit avec le format disque : :mod:`bdstyler.bdmv.compliance`.
"""
