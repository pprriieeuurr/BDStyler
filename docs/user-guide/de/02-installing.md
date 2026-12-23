# 2. BDStyler installieren

Die Installation hat zwei Teile: **BDStyler selbst**, dann **ffmpeg**, die freie Videosoftware, die
BDStyler verwendet und die nicht mitgeliefert wird.

## BDStyler herunterladen

Öffnen Sie die [neueste Version](https://github.com/pprriieeuurr/BDStyler/releases/latest) und laden Sie
unter **Assets** die Datei herunter, die zu Ihrem Computer passt:

| Ihr Computer | Installationsprogramm (empfohlen) | Portabel (nichts zu installieren) |
|---|---|---|
| Windows 10 (1809 oder neuer) oder 11, die meisten PCs (x64) | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 auf Arm (Snapdragon-PCs …) | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| Mac mit Apple-Chip (M1 und neuer), macOS 13 oder neuer | `BDStyler-<version>-macos-arm64.dmg` | |
| Mac mit Intel-Prozessor, macOS 13 oder neuer | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64: Ubuntu 22.04 oder Debian 12, oder neuer | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64: Ubuntu 24.04 oder Debian 13, oder neuer | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |
| Android 8 oder neuer (arm64) | `BDStyler-<version>-android-arm64.apk` | siehe [BDStyler unter Android](12-android.md) |

`<version>` ist die Versionsnummer, etwa `1.0.0` oder `2.0.0b1` (im Namen des Debian-Pakets steht dann
`2.0.0.b1`). Sie wissen nicht, welches Windows Sie haben? Öffnen Sie **Einstellungen › System › Info**:
„Systemtyp“ zeigt „x64-basierter Prozessor“ oder „ARM-basierter Prozessor“.

> [!NOTE]
> **Sie kommen von Version 1?** Version 2.0 wird darüber installiert, ersetzt sie und behält deren
> Einstellungen. Ein Projekt, das sie speichert, hat ein neueres Format, als Version 1 lesen kann:
> Bewahren Sie eine Kopie der Projekte auf, die Sie dort noch öffnen wollen.

> [!TIP]
> `SHA256SUMS.txt` in derselben Liste nennt eine Prüfsumme jeder Datei. Sie zu prüfen ist freiwillig; es
> beweist, dass die heruntergeladene Datei die veröffentlichte ist. Unter Windows, in PowerShell:
> `Get-FileHash .\BDStyler-1.0.0-windows-x64-setup.exe` zeigt die Prüfsumme zum Vergleichen.

## Windows

**Mit dem Installationsprogramm**: Doppelklicken Sie auf die Datei `…-setup.exe`. Es fragt, ob BDStyler
nur für Sie (ohne Administratorrechte) oder für alle Benutzer des Computers installiert werden soll und
ob sich `.bdstyler`-Projekte und `.bdtemplate`-Vorlagen mit BDStyler öffnen sollen. BDStyler erscheint
danach im Startmenü.

**Portable Version**: Entpacken Sie die Datei `…-portable.zip`, wohin Sie möchten (ein Ordner Ihrer
Dokumente, ein USB-Stick), und starten Sie `BDStyler.exe` im entpackten Ordner.

**„Der Computer wurde durch Windows geschützt“**: BDStyler ist nicht mit einem Herausgeberzertifikat
signiert, das jedes Jahr Geld kostet. Windows SmartScreen warnt Sie deshalb beim ersten Mal: Klicken Sie
auf **Weitere Informationen**, dann auf **Trotzdem ausführen**.

**Intelligente App-Steuerung**: Auf einem Computer, auf dem sie eingeschaltet ist (Windows 11,
**Windows-Sicherheit › App- und Browsersteuerung**), lehnt Windows unsignierte Programme ab und bietet
keine Ausnahme. BDStyler lässt sich dann nur [aus dem Quellcode
installieren](../../../README.md#installation-from-source) (auf Englisch), was Python erfordert.

## macOS

Öffnen Sie die `.dmg`-Datei und ziehen Sie **BDStyler** in **Programme**. Beim ersten Öffnen lehnt macOS
ab („Apple konnte nicht überprüfen …“): Öffnen Sie **Systemeinstellungen › Datenschutz & Sicherheit**,
scrollen Sie zur Meldung über BDStyler und klicken Sie auf **Dennoch öffnen**. Das ist nur einmal nötig.

## Linux

**Debian, Ubuntu und ihre Ableger**: In einem Terminal, im Ordner der heruntergeladenen Datei:

```bash
sudo apt install ./bdstyler_1.0.0_amd64.deb ffmpeg
```

Das installiert BDStyler (samt Eintrag im Anwendungsmenü), die Befehle `bdstyler` und `bdstyler-cli` sowie
ffmpeg. Ihr Dateimanager öffnet `.bdstyler`- und `.bdtemplate`-Dateien danach mit BDStyler.

**Andere Distributionen**: Entpacken Sie das `.tar.gz`-Archiv und starten Sie `BDStyler/BDStyler`. Es
verwendet die Grafikbibliotheken Ihres Desktops (OpenGL, EGL, X11 oder Wayland).

> [!WARNING]
> **Auf einem neueren Linux: ein Schritt mehr.** Auf den meisten Systemen, die neuer sind als Ubuntu 22.04
> und Debian 12 (Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora, Arch …), kann BDStyler das ffmpeg des
> Systems nicht verwenden, weil BDStyler ihm seine eigenen, älteren Bibliotheken mitgibt. Die Videos bleiben
> **? nicht analysiert**, und **Prüfen** in den Einstellungen meldet zum Beispiel **✗ ffmpeg: fehlgeschlagen
> (Code 1)**. Bis eine neue Version diesen Fehler behebt, helfen ein Befehl und eine Einstellung. Kopieren
> Sie diesen Befehl, fügen Sie ihn in ein Terminal ein und drücken Sie die **Eingabetaste**:
>
> ```bash
> mkdir -p ~/bdstyler-ffmpeg; printf '#!/bin/sh\nunset LD_LIBRARY_PATH\nexec /usr/bin/${0##*/} "$@"\n' | tee ~/bdstyler-ffmpeg/ffmpeg > ~/bdstyler-ffmpeg/ffprobe; chmod +x ~/bdstyler-ffmpeg/*
> ```
>
> Der Befehl legt in Ihrem persönlichen Ordner einen Unterordner namens `bdstyler-ffmpeg` an, mit zwei
> kleinen Dateien, die das ffmpeg des Systems ohne die Bibliotheken von BDStyler starten. Wählen Sie diesen
> Unterordner in den Einstellungen aus, wie unter [BDStyler sagen, wo ffmpeg
> ist](#bdstyler-sagen-wo-ffmpeg-ist) beschrieben. Haben Sie schon Videos hinzugefügt, wählen Sie jeden
> Titel aus und klicken Sie auf der Registerkarte **Titel** auf **Erneut analysieren**. Auf einem Computer
> mit Arm-Prozessor brauchen Ubuntu 24.04 bis 26.04, Debian 13 und Fedora 45 diesen Schritt nicht; wo er
> nicht nötig ist, ändert er nichts.

## ffmpeg installieren

BDStyler braucht **ffmpeg** und **ffprobe** (sie kommen zusammen), gebaut mit dem Encoder **libx264**.
Die üblichen Versionen haben ihn.

### Unter Windows

Am einfachsten, wenn Ihr Windows **winget** hat (Windows 11 und neuere Windows 10 haben es): Öffnen Sie
**PowerShell** oder das **Terminal** und geben Sie ein:

```powershell
winget install Gyan.FFmpeg
```

Andernfalls laden Sie eine fertige Version von der [Downloadseite von
ffmpeg](https://ffmpeg.org/download.html) herunter (Abschnitt „Windows EXE Files“), etwa eine ZIP-Datei
„release essentials“ oder „full“, und entpacken Sie sie in einen dauerhaften Ordner, etwa `C:\ffmpeg`.
Unter Windows auf Arm funktioniert auch eine x64-Version: Windows führt sie per Emulation aus.

### Unter macOS

Mit [Homebrew](https://brew.sh): `brew install ffmpeg`. Programme, die aus dem Dock gestartet werden, sehen
die Ordner des Terminals nicht: Sagen Sie BDStyler deshalb, wo ffmpeg ist (nächster Abschnitt):
`/opt/homebrew/bin` auf einem Mac mit Apple-Chip, `/usr/local/bin` auf einem Intel-Mac. Im Fenster zur
Ordnerauswahl können Sie mit **Cmd+Umschalt+G** den Pfad eintippen.

### Unter Linux

Der Befehl weiter oben, im Abschnitt [Linux](#linux), installiert ffmpeg zusammen mit BDStyler. Andernfalls:
`sudo apt install ffmpeg` oder das Paket Ihrer Distribution. Auf einem neueren Linux ist außerdem der dort
beschriebene zusätzliche Schritt nötig. Nehmen Sie unter Fedora das [vollständige ffmpeg von RPM
Fusion](https://rpmfusion.org/Howto/Multimedia): Das Paket von Fedora, `ffmpeg-free`, hat kein libx264.

### BDStyler sagen, wo ffmpeg ist

Wenn ffmpeg „im PATH“ liegt (der Liste der Ordner, in denen das System nach Programmen sucht; winget und apt
kümmern sich darum), findet BDStyler es von selbst. Andernfalls, oder um sicher zu sein:

1. Starten Sie BDStyler und öffnen Sie **Datei › Einstellungen**.
2. Klicken Sie unter **Ordner von ffmpeg und ffprobe** auf **Durchsuchen…** und wählen Sie den Ordner,
   der `ffmpeg` enthält (`ffmpeg.exe` unter Windows). Der Ordner eines entpackten Archivs genügt:
   BDStyler sieht selbst in dessen Ordner `bin` nach.
3. Klicken Sie auf **Prüfen**. Sie sollten zwei Zeilen lesen, die mit ✓ beginnen, etwa
   **✓ ffmpeg, mit libx264 — C:\ffmpeg\bin\ffmpeg.exe**. Eine Zeile, die mit ✗ beginnt, sagt, was nicht
   stimmt.
4. Klicken Sie auf **OK**.

Ein leeres Feld bedeutet: das ffmpeg aus dem PATH verwenden.

> [!NOTE]
> Die **Diagnose** einer Disc ([Die Disc erstellen](09-making-the-disc.md#die-disc-prüfen)) kann die Disc
> auch mit **libbluray** öffnen, der Bibliothek, die viele Player und VLC verwenden, wenn Ihr
> installiertes ffprobe sie enthält (viele vollständige Versionen enthalten sie). Andernfalls meldet die
> Diagnose das und erledigt alles Übrige.

## Der erste Start

Beim ersten Start zeigt BDStyler seine [Ansicht Datei](04-the-window.md#die-ansicht-datei): eine Seite
**Start** mit den ersten Vorlagen und später Ihren letzten Projekten. [Ihre erste Disc](03-first-disc.md)
beginnt dort.

Die **Einstellungen** (**Datei › Einstellungen**) enthalten außerdem:

* **Darstellung**: **Wie das System** (Standard), das den hellen oder dunklen Modus des Systems
  übernimmt und mit ihm wechselt, **Dunkel** oder **Hell**. **Ansicht › Darstellung** unten im Fenster
  ändert sie ebenfalls.
* **Akzentfarbe**: die Farbe des Fensters von BDStyler selbst, nie Ihrer Disc: Acht stehen zur Wahl, und
  **Andere…** nimmt jede Farbe an. **Ansicht › Akzentfarbe** unten im Fenster ändert sie ebenfalls.
* **Titelleiste des Systems verwenden** (nur Windows): behält die Titelleiste von Windows statt der, die
  BDStyler zeichnet. Das gilt ab dem nächsten Start von BDStyler.
* **Sprache der Oberfläche**: **Automatisch (Systemsprache)**, Englisch, Französisch, Deutsch, Spanisch
  oder Italienisch. Die neue Sprache gilt ab dem nächsten Start von BDStyler.

## Aktualisieren und deinstallieren

**Aktualisieren**: **Neueste Version online** auf der Seite **Hilfe** der Ansicht Datei öffnet die Seite
der neuesten Version; vergleichen Sie ihre Nummer mit der Version, die auf dieser Seite **Hilfe** steht.
BDStyler prüft das nie von selbst, weil es nie ins Netz geht. Installieren Sie die neue Version über die
alte: Ihre Einstellungen, Vorlagen und Projekte bleiben erhalten.

**Deinstallieren**: wie jedes Programm Ihres Systems (unter Windows: **Einstellungen › Apps**). BDStyler
bewahrt seine Einstellungen, sein Protokoll und Ihre Vorlagen in einem eigenen Ordner auf, den die
Deinstallation stehen lässt:

| System | Ordner |
|---|---|
| Windows | `%APPDATA%\BDStyler` (in die Adressleiste des Datei-Explorers eingeben) |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler` |

Löschen Sie ihn ebenfalls, wenn Sie keine Spuren hinterlassen wollen. Ihre Projekte und Discs liegen
dort, wo Sie sie gespeichert haben.

Weiter: [Ihre erste Disc, Schritt für Schritt](03-first-disc.md).
