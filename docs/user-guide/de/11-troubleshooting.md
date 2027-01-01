# 11. Wenn etwas schiefgeht

Suchen Sie Ihr Problem unten. Steht es nicht dort oder hilft die Lösung nicht, siehe
[Hilfe bekommen](#hilfe-bekommen) am Ende.

## Installieren und starten

### Windows verweigert den Start von BDStyler

* „Der Computer wurde durch Windows geschützt“: Klicken Sie auf **Weitere Informationen**, dann auf
  **Trotzdem ausführen** (siehe [BDStyler installieren](02-installing.md#windows)).
* Die Intelligente App-Steuerung lehnt unsignierte Programme ausnahmslos ab: BDStyler läuft dann nur aus
  seinem Quellcode.

### macOS meldet „Apple konnte nicht überprüfen …“

Öffnen Sie **Systemeinstellungen › Datenschutz & Sicherheit** und klicken Sie neben der Meldung zu
BDStyler auf **Dennoch öffnen**, einmal.

### ffmpeg wird nicht gefunden oder hat kein libx264

Die Videos zeigen **? nicht analysiert** (ein grauer Punkt im linken Bereich), und das Fenster **Disc
kompilieren** sagt, dass ffmpeg nicht gefunden wird. Installieren Sie ffmpeg, legen Sie dann seinen Ordner
unter **Datei › Einstellungen** fest und klicken Sie auf **Prüfen**: Beide Zeilen müssen mit ✓ beginnen, und
in der Zeile von ffmpeg muss **mit libx264** stehen. Siehe [ffmpeg
installieren](02-installing.md#ffmpeg-installieren). Wählen Sie danach jeden Titel aus und klicken Sie auf
der Registerkarte **Titel** auf **Erneut analysieren**.

Vor Version 2.1.3 (und in den früheren Versionsreihen vor 2.0.5, 1.6.6, 1.5.7 und 1.4.11) kann BDStyler das ffmpeg der meisten neueren Linux-Systeme nicht verwenden, auch wenn es
installiert ist (**✗ ffmpeg: fehlgeschlagen**, mit Code 1 oder 127).

### Die Oberfläche ist in der falschen Sprache

**Datei › Einstellungen › Sprache der Oberfläche**, dann BDStyler neu starten.

### Ein Bereich ist verschwunden

Klicken Sie unten im Fenster auf **Ansicht** und haken Sie **Bereich für Menüs und Titel**,
**Ebenenbereich** oder **Eigenschaftenbereich** an.

## Videos und Projekte

### Ein Video ist nicht analysiert

Der Titel zeigt **? nicht analysiert** (ein grauer Punkt): ffprobe konnte die Datei nicht lesen, oder ffmpeg
wurde nicht gefunden oder startet nicht. Die Statusleiste hat beim Hinzufügen des Videos gesagt, warum. Ist
keines Ihrer Videos analysiert, liegt es meist an ffmpeg: siehe
[oben](#ffmpeg-wird-nicht-gefunden-oder-hat-kein-libx264). Sind die anderen analysiert, prüfen Sie, ob sich
die Datei in einem Videoplayer wie VLC öffnen lässt. Wenn ja, speichern Sie sie mit einem Videokonverter neu
(MP4 mit H.264-Video ist am sichersten) und wählen Sie dann die umgewandelte Datei mit **Video ersetzen…**
(auf der Registerkarte **Titel** oder per Rechtsklick auf den Titel). Wenn nein, ist die Datei beschädigt.

### Ein Video hat keine Videospur

Der Titel zeigt **✗ keine Videospur** (ein roter Punkt): Die Datei enthält nur Ton oder kein Bild, das
BDStyler verwenden kann. Wählen Sie mit **Video ersetzen…** eine andere Datei.

### Ein Video ist mit ↻ markiert (zu konvertieren)

Das ist normal (ein bernsteinfarbener Punkt im linken Bereich): Das Video wird beim Erstellen der Disc ins
Blu-ray-Format umgewandelt. Nichts zu tun.

### Beim Öffnen eines Projekts fehlen Dateien

Ein Projekt merkt sich, wo seine Videos, Bilder, Untertitel und Musikstücke liegen. Haben Sie sie
verschoben oder umbenannt oder das Projekt auf einem anderen Computer geöffnet, listet BDStyler sie unter
**Fehlende Dateien** auf und bietet **In einem Ordner suchen…** an: Wählen Sie den Ordner, in dem sie
jetzt liegen, und BDStyler findet sie anhand ihrer Namen. Bewahren Sie Ihre Dateien im Ordner des
Projekts (oder in Ordnern darin) auf, um alles zusammen zu verschieben.

### Die Bewegungen ruckeln auf der Disc

Ein Video mit 25, 30, 50 oder 60 Bildern pro Sekunde wird in die Bildrate der Disc umgewandelt (23,976,
es sei denn, Sie haben eine andere gewählt), wobei Bilder wiederholt oder ausgelassen werden. Die
Prüfungen im Fenster **Disc kompilieren** sagen das für jeden Titel, mit der Zahl der verlorenen Bilder.
Auf einer 23,976-Disc verliert ein Video mit 25 Bildern pro Sekunde ein Bild pro Sekunde und eines mit
30 sechs; ein Video mit 59,94 oder 60 auf einer 25-Disc verliert Bilder ungleichmäßig, was sich bei einem
Schwenk als Ruckeln zeigt. Ein Video mit 24 auf einer 23,976-Disc oder mit 30 auf einer 29,97-Disc
verliert etwa alle 40 Sekunden ein Bild, was niemand sieht. Wenn die meisten Ihrer Videos 25 oder 30
Bilder pro Sekunde haben, öffnen Sie dieses Fenster und wählen Sie bei **Bildrate** 25 oder 29.97 (das
Fenster schlägt die Bildrate vor, die zu Ihren Videos passt): Sie werden dann so abgespielt, wie sie
gefilmt wurden. Siehe [Die Disc erstellen](09-making-the-disc.md#kodierung) und
[Videos und Titel](05-videos-and-titles.md#gut-zu-wissen).

## Die Disc erstellen

### Die Schaltfläche Kompilieren bleibt grau

Eine mit ✗ markierte Zeile in den **Prüfungen** blockiert die Disc: Lesen Sie sie und beheben Sie, was
sie sagt. Die häufigsten sind in [Die Disc erstellen](09-making-the-disc.md#die-prüfungen) aufgeführt.

### Die Disc ist zu groß

Die Prüfungen oder das Ende der Kompilierung sagen, dass die Disc mehr braucht, als die gewählte Disc
fasst.

* Wählen Sie **BD-50** bei **Disc**, wenn Sie Discs mit 50 GB haben (bei einer Disc auf DVD **DVD-9 AVCHD**,
  wenn Sie DVD+R DL haben).
* Oder wählen Sie **Video: An die Disc angepasst**: Die Qualität passt sich an, um die Disc zu füllen,
  nicht mehr.
* Oder entfernen Sie einen Titel, oder verteilen Sie die Titel auf zwei Discs (zwei Projekte).
* Auch Menüs mit Musik oder mit einem [Video dahinter](06-menus.md#ein-video-hinter-einem-menü) belegen
  Platz: Wählen Sie eine kürzere [**Menüdauer**](06-menus.md#die-dauer-eines-menüs) oder einen festen
  Hintergrund statt eines Videos.

### Es ist nicht genug Platz frei

Der Disc-Ordner und das ISO-Abbild sind jeweils so groß wie die Disc, dazu kommt Platz, während BDStyler
arbeitet. Schaffen Sie Platz auf Ihrer Festplatte, oder wählen Sie einen **Disc-Ordner** und ein
**ISO-Abbild** auf einer anderen Festplatte.

### Die Kompilierung ist fehlgeschlagen

Das Protokoll des Fensters sagt, was fehlgeschlagen ist. Die üblichen Ursachen: Die Festplatte ist voll,
eine Videodatei wurde verschoben oder liegt auf einer Festplatte, die getrennt wurde, oder ffmpeg ist an
einer beschädigten Datei gescheitert. Beheben Sie die Ursache und kompilieren Sie erneut. Andernfalls
bewahren Sie das Protokoll auf und [bitten Sie um Hilfe](#hilfe-bekommen).

## Brennen

### Der Brenner wird nicht gefunden

* Prüfen Sie, ob er angeschlossen und eingeschaltet ist (manche USB-Brenner brauchen ihr Netzteil), und
  klicken Sie dann auf **Aktualisieren**.
* Schließen Sie andere Programme, die ihn verwenden könnten (einen Player, ein anderes Brennprogramm).
* Prüfen Sie unter Windows, ob der Brenner im Datei-Explorer erscheint.

### Der Brenner lehnt die Disc ab

Die Zeile **Disc** des Fensters **Disc brennen** sagt, warum:

* **Die Disc im Brenner ist bereits gebrannt: Es wird eine leere oder wiederbeschreibbare Disc benötigt.**
  oder **Die BD-R im Brenner wurde bereits gebrannt: Es wird eine leere oder wiederbeschreibbare Disc
  benötigt.** (die Art der Disc kann eine andere sein): Legen Sie eine leere Disc ein oder eine
  wiederbeschreibbare (BD-RE, DVD±RW), die BDStyler nach Rückfrage löscht.
* **Die Disc im Brenner ist eine DVD-R DL, die BDStyler nicht brennt: Nehmen Sie eine DVD+R DL.**
* **Die Disc im Brenner ist eine CD-R: BDStyler brennt BD-R, BD-RE, DVD±R und DVD±RW.** (oder eine andere
  Art von Disc): Legen Sie eine von diesen ein.
* **Die Disc im Brenner ist weder eine beschreibbare BD noch eine beschreibbare DVD.**
* **Dieser Brenner brennt keine Blu-ray-Discs: Er braucht eine leere oder wiederbeschreibbare DVD.**: Ein
  DVD-Brenner brennt nur eine [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell). Für
  eine Blu-ray-Disc nehmen Sie einen Blu-ray-Brenner.
* **Dieses Laufwerk brennt weder Blu-ray-Discs noch DVDs.**: Nehmen Sie ein anderes Laufwerk.
* **Das Abbild (…) passt nicht auf die Disc (…).**: Legen Sie eine größere Disc ein (das Abbild einer DVD-9
  braucht eine DVD+R DL) oder erstellen Sie eine kleinere.

### Das Brennen ist fehlgeschlagen

* Versuchen Sie eine andere Disc, am besten einer anderen Marke. Notieren Sie die Meldung im Protokoll.
* Behalten Sie die Geschwindigkeit **Automatisch** (höchstens 2× bei einer Blu-ray-Disc, 4× bei einer DVD).
* Schließen Sie den Brenner direkt am Computer an, mit seinem Netzteil.
* Eine einmal beschreibbare Disc (BD-R, DVD±R), deren Schreiben begonnen hatte, ist verloren; eine
  wiederbeschreibbare (BD-RE, DVD±RW) kann erneut gebrannt werden. Die Meldung sagt, was zutrifft: **Die
  Disc kann erneut gebrannt werden.**, **Die Disc ist unbrauchbar.** oder **Die Disc wurde nicht
  angerührt.**; bei einer DVD-R ist auch **Die Spur war reserviert: Die Disc ist vielleicht unbrauchbar.**
  möglich.
* Versuchen Sie **Systemprogramm…** oder ein anderes Brennprogramm mit demselben ISO-Abbild: Schlägt es
  ebenfalls fehl, liegt die Ursache bei der Disc oder beim Brenner.

### „Die Disc ist gebrannt, aber … sie wurde nicht überprüft“

Der Brenner hat die Disc nach dem Brennen nicht zurückgelesen. Nehmen Sie die Disc heraus, legen Sie sie
wieder ein und klicken Sie im Fenster **Disc brennen** auf **Disc überprüfen** (mit dem ISO-Abbild, das
gebrannt wurde): So erfahren Sie, ob die Disc in Ordnung ist ([Eine Disc
überprüfen](10-burning.md#eine-disc-überprüfen)).

### „Die Disc im Brenner wurde nicht gewechselt“

Beim Brennen mehrerer Kopien wartet BDStyler auf eine Disc, die nicht die gerade gebrannte ist ([Woher
BDStyler weiß, dass Sie die Disc gewechselt
haben](10-burning.md#woher-bdstyler-weiß-dass-sie-die-disc-gewechselt-haben)). Öffnen Sie das Fach, nehmen
Sie die gebrannte Disc heraus, legen Sie die nächste ein und schließen Sie das Fach.

## Die Disc abspielen

### Der Player liest die Disc gar nicht

* Prüfen Sie die Disc: **Datei › Disc diagnostizieren**, wobei Sie das Laufwerk des Brenners mit
  **Ordner…** wählen.
* Probieren Sie die Disc in einem anderen Player oder in einem Computer aus.
* Manche Player lesen keine BD-R vom Typ „LTH“ oder keine BD-RE: Versuchen Sie eine gewöhnliche BD-R.
* Eine [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell) braucht einen Blu-ray-Player,
  der AVCHD-Discs liest; ein DVD-Player kann sie nicht abspielen, und noch kein Player wurde damit
  ausprobiert. Das Abbild einer Blu-ray-Disc, auf eine DVD gebrannt, ist keine AVCHD-Disc: Kompilieren Sie
  ein Projekt, dessen Disc eine DVD-5 oder eine DVD-9 ist.
* Reinigen Sie die Disc und prüfen Sie, ob der Player aktuell ist (sein Hersteller bietet Updates an).

### Das Menü erscheint ohne Schaltflächen

Discs, die BDStyler vor Version 0.11.0 erstellt hat, zeigten auf manchen Playern keine Schaltflächen:
Kompilieren Sie das Projekt mit einer aktuellen Version neu. Tut eine Disc, die BDStyler 1.0 oder neuer
erstellt hat, das, melden Sie es bitte.

### Die falsche Sprache oder die falschen Untertitel laufen

Eine Menüschaltfläche wählt eine Spur über ihre **Nummer**, außer wenn sie [nach
Sprache](07-buttons.md#nach-sprache-auswählen) wählt. Bei einer Nummer prüfen Sie auf der Registerkarte
**Titel** jedes Titels, ob die Spuren überall in derselben Reihenfolge stehen
([mehr dazu](07-buttons.md#die-gewählte-sprache-bleibt-erhalten)). Bei einer Sprache spielt jeder Titel seine
erste Spur in dieser Sprache: Prüfen Sie die Sprache und die Reihenfolge seiner Spuren.

### Die Pop-up-Taste tut nichts

Pop-up-Menüs sind experimentell. Was zu prüfen ist, steht in den
[Fragen](13-glossary-and-faq.md#die-pop-up-taste-tut-auf-meinem-player-nichts).

### Der Bildschirm wird schwarz, wenn die Musik eines Menüs neu beginnt

Menümusik ist experimentell (siehe [Menüs](06-menus.md#musik)). Entfernen Sie die Musik aus dem Menü,
wenn Ihr Player das tut, und melden Sie es. Ein Menü mit Musik oder mit einem Video dahinter beginnt neu,
wenn sein Clip zu Ende ist: Mit einer längeren [**Menüdauer**](06-menus.md#die-dauer-eines-menüs), etwa
**Automatisch (≥ 5 min)**, geschieht das seltener.

## Wenn BDStyler stoppt

### BDStyler wurde unerwartet geschlossen, oder der Computer ist ausgefallen

Starten Sie BDStyler erneut. Hatte ein Projekt ungespeicherte Änderungen, bietet BDStyler die Kopie an,
die es beiseitegelegt hatte (**Wiederherstellung von Projekten**):

* **Wiederherstellen** öffnet das Projekt wieder, wie es war, als geändert markiert, ohne seine Datei
  anzurühren: Speichern Sie es, um es zu behalten.
* **Kopie löschen** verwirft sie.
* **Später** fragt beim nächsten Start erneut.

### „Unerwarteter Fehler“

Ein Fenster teilt Ihnen mit, dass in BDStyler etwas schiefgegangen ist. Meist können Sie weiterarbeiten;
speichern Sie Ihr Projekt zur Sicherheit unter einem neuen Namen. **Details kopieren** legt die
technischen Details in die Zwischenablage, für eine Meldung; **Das Problem melden…** öffnet die Seite, auf
der Probleme gemeldet werden; **Protokollordner öffnen** zeigt das Protokoll.

## Hilfe bekommen

**Datei › Hilfe** zeigt die Version von BDStyler und fasst zusammen:

* **Online-Dokumentation** (**F1**, auf einem Mac **Cmd+?**): dieses Handbuch auf der
  [Website von BDStyler](https://pprriieeuurr.github.io/BDStyler/de/docs/), mit einem Suchfeld, in der Sprache
  der Oberfläche. Bis Version 2.1.1 öffnet sich stattdessen die Seite von BDStyler auf GitHub, die auch zu
  diesem Handbuch führt.
* **Neueste Version online**: die Seite der neuesten Version. Vergleichen Sie sie mit Ihrer Version: Ihr
  Problem ist vielleicht schon behoben.
* **Problem melden…**: die Seite, auf der Probleme gemeldet werden, mit einem auszufüllenden Formular. Sie
  brauchen ein kostenloses GitHub-Konto.
* **Protokollordner öffnen**: der Ordner des Protokolls, `bdstyler.log` (was BDStyler getan hat: die
  geöffneten und gespeicherten Projekte, die Schritte jeder Kompilierung, jeden unerwarteten Fehler) und
  `crash.log` (was sich sagen ließ, als BDStyler endgültig stoppte).

Eine nützliche Meldung sagt:

1. was Sie getan haben, was Sie erwartet haben und was stattdessen geschehen ist;
2. die Version von BDStyler (**Datei › Hilfe**) und Ihr System;
3. bei einer Disc, die ein Player ablehnt: Marke und Modell des Players und was **Datei › Disc
   diagnostizieren** über die Disc sagt;
4. das Protokoll, wenn es hilft.

Meldungen werden auf Englisch geschrieben, aber eine Meldung auf Deutsch ist besser als keine.

> [!NOTE]
> Das Protokoll bleibt auf Ihrem Computer: BDStyler sendet nie etwas. Es enthält die Namen Ihrer Dateien
> und Ordner: Lesen Sie es, bevor Sie es einer Meldung beifügen.

Weiter: [BDStyler unter Android](12-android.md).
