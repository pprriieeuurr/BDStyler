# BDStyler documentation

BDStyler makes Blu-ray discs with interactive menus from your videos, on Windows, macOS, Linux and
Android, and burns them; since 2.6.0 it also makes AVCHD discs on DVD (experimental). This documentation
describes **BDStyler 2.14**.

## For everyone

The **[user guide](user-guide/README.md)** explains BDStyler from installing it to watching the disc on a
player, and assumes nothing. It is written in every language of the application:

| | |
|---|---|
| English | [BDStyler user guide](user-guide/en/README.md) |
| Français | [Guide de l'utilisateur de BDStyler](user-guide/fr/README.md) |
| Deutsch | [BDStyler-Benutzerhandbuch](user-guide/de/README.md) |
| Español | [Guía del usuario de BDStyler](user-guide/es/README.md) |
| Italiano | [Guida dell'utente di BDStyler](user-guide/it/README.md) |

The [web site](https://pprriieeuurr.github.io/BDStyler/docs/) shows the same chapters with a search, next to
[tutorials](https://pprriieeuurr.github.io/BDStyler/tutorials/) that make a whole disc step by step.

In BDStyler, **File** › **Help** › **Online documentation** (**F1**) opens the documentation on the web site,
in the language of the interface; up to version 2.1.1, it opens the page of the project, which leads here.

## For experienced users

* The **[advanced guide](advanced-guide/README.md)** explains what BDStyler puts on a disc and why: the
  encoding, subtitles, menus as a player sees them, templates, the files that BDStyler writes, the command
  line, the checks, the burning engine, Android, and the known limits.
* The **[reference](reference/README.md)** lists every command and shortcut, every message of the checks,
  and every field of the project file.

Both are in English.

## For developers

* [ARCHITECTURE.md](ARCHITECTURE.md): the source tree, the role of each module, the design decisions and
  the tests.
* [BLURAY_MENUS.md](BLURAY_MENUS.md): how interactive Blu-ray menus can be made, and why BDStyler makes
  them the way it does.
* [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md): the trial of `bdmvkit` and `udfkit`, which write the disc and its
  image.
* [QUALIFICATION.md](QUALIFICATION.md): the qualification disc, and the trials on real players and
  burners.
* [CONTRIBUTING.md](../CONTRIBUTING.md): reporting a problem, trying a disc on a player, translating,
  changing the code.
* [CHANGELOG.md](../CHANGELOG.md): what each release changed.
