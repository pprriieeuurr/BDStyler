# 2. Installer BDStyler

L'installation se fait en deux temps : **BDStyler lui-même**, puis **ffmpeg**, le logiciel vidéo libre
dont BDStyler se sert et qui n'est pas fourni avec lui.

## Télécharger BDStyler

Ouvrez la [dernière version](https://github.com/pprriieeuurr/BDStyler/releases/latest) et, sous
**Assets**, téléchargez le fichier qui correspond à votre ordinateur :

| Votre ordinateur | Installateur (conseillé) | Portable (rien à installer) |
|---|---|---|
| Windows 10 (1809 ou plus récent) ou 11, la plupart des PC (x64) | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 sur Arm (PC Snapdragon…) | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| Mac à puce Apple (M1 et suivantes), macOS 13 ou plus récent | `BDStyler-<version>-macos-arm64.dmg` | |
| Mac à processeur Intel, macOS 13 ou plus récent | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64 : Ubuntu 22.04 ou Debian 12, ou plus récent | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64 : Ubuntu 24.04 ou Debian 13, ou plus récent | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |
| Android 8 ou plus récent (arm64) | `BDStyler-<version>-android-arm64.apk` | voir [BDStyler sur Android](12-android.md) |

`<version>` est le numéro de la version, comme `1.0.0` ou `2.0.0b1` (que le nom du paquet Debian écrit
`2.0.0.b1`). Vous ne savez pas quel Windows vous avez ? Ouvrez **Paramètres › Système › Informations
système** : « Type du système » indique « processeur x64 » ou « processeur ARM ».

> [!NOTE]
> **Vous venez de la version 1 ?** La version 2.0 s'installe par-dessus, la remplace et garde ses
> préférences. Un projet qu'elle enregistre est d'un format plus récent que ce que la version 1 sait
> lire : gardez une copie des projets que vous voulez encore y ouvrir.

> [!TIP]
> `SHA256SUMS.txt`, dans la même liste, donne une empreinte de chaque fichier. La vérifier est
> facultatif ; cela prouve que le fichier téléchargé est bien celui qui a été publié. Sous Windows, dans
> PowerShell : `Get-FileHash .\BDStyler-1.0.0-windows-x64-setup.exe` affiche l'empreinte à comparer.

## Windows

**Avec l'installateur** : double-cliquez sur le fichier `…-setup.exe`. Il demande s'il faut installer
BDStyler pour vous seul (sans droits d'administrateur) ou pour tous les utilisateurs de l'ordinateur, et
si les projets `.bdstyler` et les modèles `.bdtemplate` doivent s'ouvrir avec BDStyler. BDStyler apparaît
ensuite dans le menu Démarrer.

**Version portable** : décompressez le fichier `…-portable.zip` où vous voulez (un dossier de vos
documents, une clé USB), puis lancez `BDStyler.exe` dans le dossier décompressé.

**« Windows a protégé votre ordinateur »** : BDStyler n'est pas signé par un certificat d'éditeur, qui
coûte de l'argent chaque année. Windows SmartScreen vous prévient donc la première fois : cliquez sur
**Informations complémentaires**, puis sur **Exécuter quand même**.

**Contrôle intelligent des applications** : sur un ordinateur où il est activé (Windows 11, **Sécurité
Windows › Contrôle des applications et du navigateur**), Windows refuse les programmes non signés et
n'offre aucune exception. BDStyler ne peut alors être [installé que depuis son code
source](../../../README.md#installation-from-source) (en anglais), ce qui demande Python.

## macOS

Ouvrez le fichier `.dmg` et faites glisser **BDStyler** dans **Applications**. À la première ouverture,
macOS refuse (« Apple n'a pas pu confirmer… ») : ouvrez **Réglages Système › Confidentialité et
sécurité**, descendez jusqu'au message qui concerne BDStyler et cliquez sur **Ouvrir quand même**. Vous
ne le faites qu'une fois.

## Linux

**Debian, Ubuntu et leurs dérivées** : dans un terminal, dans le dossier du fichier téléchargé :

```bash
sudo apt install ./bdstyler_1.0.0_amd64.deb ffmpeg
```

Cela installe BDStyler, avec son entrée dans le menu des applications, les commandes `bdstyler` et
`bdstyler-cli`, et ffmpeg. Votre gestionnaire de fichiers ouvre ensuite les fichiers `.bdstyler` et
`.bdtemplate` avec BDStyler.

**Autres distributions** : décompressez l'archive `.tar.gz` et lancez `BDStyler/BDStyler`. Il utilise les
bibliothèques graphiques de votre bureau (OpenGL, EGL, X11 ou Wayland).

> [!WARNING]
> **Sur un Linux récent, une étape de plus.** Sur la plupart des systèmes plus récents qu'Ubuntu 22.04 et
> Debian 12 (Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora, Arch…), BDStyler ne peut pas se servir du
> ffmpeg du système, parce qu'il lui transmet ses propres bibliothèques, plus anciennes. Les vidéos
> affichent **? non analysé**, et **Vérifier**, dans les préférences, répond par exemple **✗ ffmpeg : a
> échoué (code 1)**. En attendant qu'une nouvelle version corrige ce défaut, copiez cette commande,
> collez-la dans un terminal et appuyez sur **Entrée** :
>
> ```bash
> mkdir -p ~/bdstyler-ffmpeg; printf '#!/bin/sh\nunset LD_LIBRARY_PATH\nexec /usr/bin/${0##*/} "$@"\n' | tee ~/bdstyler-ffmpeg/ffmpeg > ~/bdstyler-ffmpeg/ffprobe; chmod +x ~/bdstyler-ffmpeg/*
> ```
>
> Elle crée dans votre dossier personnel un dossier `bdstyler-ffmpeg`, avec deux petits fichiers qui lancent
> le ffmpeg du système sans les bibliothèques de BDStyler. Choisissez ce dossier dans les préférences, comme
> l'explique [Indiquer à BDStyler où est ffmpeg](#indiquer-à-bdstyler-où-est-ffmpeg). Si vous avez déjà
> ajouté des vidéos, sélectionnez chaque titre et cliquez sur **Analyser à nouveau** dans l'onglet
> **Titre**. Sur un ordinateur Arm, Ubuntu 24.04 à 26.04, Debian 13 et Fedora 45 n'ont pas besoin de cette
> étape ; là où elle n'est pas nécessaire, elle ne change rien.

## Installer ffmpeg

BDStyler a besoin de **ffmpeg** et de **ffprobe** (ils viennent ensemble), compilés avec l'encodeur
**libx264**. Les versions courantes l'ont.

### Sous Windows

Le plus simple, si votre Windows a **winget** (Windows 11 et les Windows 10 récents l'ont) : ouvrez
**PowerShell** ou le **Terminal** et tapez :

```powershell
winget install Gyan.FFmpeg
```

Sinon, téléchargez une version toute prête depuis la [page de téléchargement de
ffmpeg](https://ffmpeg.org/download.html) (rubrique « Windows EXE Files »), par exemple un fichier zip
« release essentials » ou « full », et décompressez-le dans un dossier qui restera, comme `C:\ffmpeg`.
Sous Windows sur Arm, une version x64 fonctionne aussi : Windows l'exécute grâce à son émulation.

### Sous macOS

Avec [Homebrew](https://brew.sh) : `brew install ffmpeg`. Les programmes lancés depuis le Dock ne voient
pas les dossiers du Terminal : indiquez donc à BDStyler où est ffmpeg (section suivante) :
`/opt/homebrew/bin` sur un Mac à puce Apple, `/usr/local/bin` sur un Mac Intel. Dans la boîte de choix
du dossier, **Cmd+Maj+G** permet de taper le chemin.

### Sous Linux

La commande donnée plus haut, dans la section [Linux](#linux), installe ffmpeg avec BDStyler. Sinon :
`sudo apt install ffmpeg`, ou le paquet de votre distribution. Sur un Linux récent, il faut en plus l'étape
décrite, elle aussi, dans la section Linux. Sous Fedora, prenez le [ffmpeg complet de RPM
Fusion](https://rpmfusion.org/Howto/Multimedia) : le paquet de Fedora, `ffmpeg-free`, n'a pas libx264.

### Indiquer à BDStyler où est ffmpeg

Si ffmpeg est « dans le PATH » (la liste des dossiers où le système cherche les programmes, ce dont winget
et apt s'occupent), BDStyler le trouve tout seul. Sinon, ou pour en être sûr :

1. Lancez BDStyler et ouvrez **Fichier › Préférences**.
2. Sous **Dossier de ffmpeg et ffprobe**, cliquez sur **Parcourir…** et choisissez le dossier qui contient
   `ffmpeg` (`ffmpeg.exe` sous Windows). Le dossier d'une archive décompressée suffit : BDStyler regarde
   tout seul dans son dossier `bin`.
3. Cliquez sur **Vérifier**. Vous devez lire deux lignes commençant par ✓, comme
   **✓ ffmpeg, avec libx264 — C:\ffmpeg\bin\ffmpeg.exe**. Une ligne commençant par ✗ dit ce qui ne va
   pas.
4. Cliquez sur **OK**.

Laisser le champ vide veut dire : utiliser le ffmpeg du PATH.

> [!NOTE]
> Le **diagnostic** d'un disque ([Fabriquer le disque](09-making-the-disc.md#vérifier-le-disque)) peut
> aussi ouvrir le disque avec **libbluray**, la bibliothèque qu'utilisent de nombreux lecteurs et VLC, si
> le ffprobe que vous avez installé l'inclut (beaucoup de versions complètes l'incluent). Sinon, le
> diagnostic le signale et fait tout le reste.

## Le premier lancement

À son premier lancement, BDStyler affiche sa [vue Fichier](04-the-window.md#la-vue-fichier) : une page
**Accueil** avec les premiers modèles et, plus tard, vos projets récents.
[Votre premier disque](03-first-disc.md) part de là.

Les **Préférences** (**Fichier › Préférences**) contiennent aussi :

* **Apparence** : **Selon le système** (par défaut), qui prend le mode clair ou sombre du système et
  change avec lui, **Sombre** ou **Clair**. **Affichage › Apparence**, en bas de la fenêtre, la change
  aussi.
* **Couleur principale** : la couleur de la fenêtre de BDStyler elle-même, jamais de votre disque : huit
  sont proposées, et **Autre…** accepte n'importe quelle couleur. **Affichage › Couleur principale**, en
  bas de la fenêtre, la change aussi.
* **Utiliser la barre de titre du système** (Windows seulement) : garde la barre de titre de Windows au
  lieu de celle que dessine BDStyler. Elle est utilisée à partir du prochain lancement de BDStyler.
* **Langue de l'interface** : **Automatique (langue du système)**, anglais, français, allemand, espagnol
  ou italien. La nouvelle langue s'applique au lancement suivant de BDStyler.

## Mettre à jour et désinstaller

**Mettre à jour** : **Dernière version en ligne**, sur la page **Aide** de la vue Fichier, ouvre la page
de la version la plus récente ; comparez son numéro avec la version écrite sur cette page **Aide**.
BDStyler ne vérifie jamais tout seul, car il ne va jamais sur le réseau. Installez la nouvelle version
par-dessus l'ancienne : vos préférences, vos modèles et vos projets restent.

**Désinstaller** : comme n'importe quel programme de votre système (sous Windows : **Paramètres ›
Applications**). BDStyler garde ses préférences, son journal et vos modèles dans un dossier à lui, que la
désinstallation laisse en place :

| Système | Dossier |
|---|---|
| Windows | `%APPDATA%\BDStyler` (tapez-le dans la barre d'adresse de l'Explorateur de fichiers) |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler` |

Supprimez-le aussi si vous ne voulez laisser aucune trace. Vos projets et vos disques sont là où vous les
avez enregistrés.

Suite : [Votre premier disque, pas à pas](03-first-disc.md).
