# BDStyler-Benutzerhandbuch

Dieses Handbuch richtet sich an alle und setzt nichts voraus: Sie haben Videos (einen Film, eine
Hochzeit, einen Urlaub, ein Konzert …) und möchten eine **Blu-ray-Disc**, die ein Blu-ray-Player im
Wohnzimmer abspielt, mit einem Menü, das Sie selbst gestaltet haben (seit 2.6.0 kann eine solche Disc als
Experiment auch auf einer DVD erstellt werden:
[AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell)). Sie müssen nicht wissen,
wie eine Blu-ray innen funktioniert: Das Handbuch erklärt jeden Begriff, wenn er zum ersten Mal vorkommt,
und das [Glossar](13-glossary-and-faq.md#glossar) fasst alle zusammen.

Das Handbuch beschreibt **BDStyler 2.14**, dessen Fenster, neu in 2.0, unter Windows, Linux und macOS gleich
ist ([Das Fenster](04-the-window.md) zeigt seine Teile). Version 2.1 erstellt dieselben Discs wie
Version 1.6, abgesehen von den Effekten der Menüs (Konturen, Schatten, Farbverläufe, gedrehte Formen,
durchscheinende Bilder) ([wie Sie sie bekommen](02-installing.md#bdstyler-herunterladen)). Das
[Pop-up-Menü eines Titels](05-videos-and-titles.md#pop-up-menü) ist neu in 2.4.0 (experimentell).

Neu in 2.14.0: Mit **Originalton** wird eine
[TrueHD-Spur unverändert kopiert](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original),
Dolby Atmos eingeschlossen, mit einem AC-3-Kern, den BDStyler ihr hinzufügt (experimentell, auf keinem Player
erprobt).

Neu in 2.13.0: Die Beschriftung einer Schaltfläche kann eine [Kontur und einen Schatten](07-buttons.md#kontur-und-schatten-der-beschriftung)
haben, eine Vorlage lässt sich [auf das offene Projekt anwenden](06-menus.md#ihrem-projekt-die-menüs-einer-vorlage-geben),
Kapitel lassen sich [aus einer Datei lesen](05-videos-and-titles.md#kapiteldateien), und ein Menü kann
[nach einer gewählten Zeit etwas tun](06-menus.md#was-nach-einem-menü-geschieht) (experimentell); **Links** und
**Rechts** führen in einem Schaltflächenraster auch von einer Zeile zur nächsten. Nichts davon wurde auf einem
Player erprobt.

Neu in 2.12.0: [**Leeren Platzhalter hinzufügen**](05-videos-and-titles.md#einen-leeren-platzhalter-hinzufügen)
gibt einem Projekt mehr Videoplatzhalter, als es Videos hat, für eine eigene Vorlage (nur mit
automatischen Tests geprüft).

Neu in 2.11.0: Eine Schaltfläche kann [Titel nacheinander abspielen](07-buttons.md#titel-nacheinander-abspielen)
und [Ton und Untertitel nach ihrer Sprache wählen](07-buttons.md#nach-sprache-auswählen). Die
[Fortsetzen-Schaltfläche](07-buttons.md#die-fortsetzen-schaltfläche-experimentell), die
[Foto-Diashows](05-videos-and-titles.md#foto-diashows-experimentell) und der
[Import eines DVDStyler-Projekts](04-the-window.md#ein-dvdstyler-projekt-importieren-experimentell) sind neu
und experimentell. Nichts, was in 2.11.0 neu ist, wurde auf einem Player ausprobiert. Der
[Android-Editor](12-android.md) bekommt die Auswahl mehrerer Elemente, Kopieren und Einfügen, die Simulation
und eigene Vorlagen; nichts davon wurde bisher auf einem Telefon oder einem Tablet ausprobiert.

Diese Übersetzung folgt der [englischen Fassung](../en/README.md), die maßgeblich ist. Die Bildschirmfotos
zeigen die englische Oberfläche; die Namen der Schaltflächen und Menüs stehen hier so, wie BDStyler sie
auf Deutsch anzeigt.

> [!IMPORTANT]
> BDStyler ist jung. Seine Discs werden von unabhängiger Software geprüft, aber **bisher haben sie nur
> zwei Player abgespielt** (ein LG BD350 und ein Panasonic DP-UB150). Bevor Sie eine Disc brennen, auf die es ankommt, lesen
> Sie, [was ausprobiert wurde](../../advanced-guide/10-compatibility-and-limits.md) (auf Englisch), und
> probieren Sie wenn möglich zuerst eine [wiederbeschreibbare Disc](10-burning.md#welche-disc-kaufen)
> aus.

## Inhalt

1. [Was BDStyler macht](01-what-bdstyler-does.md): eine Disc mit Menüs, was Sie brauchen, wichtige
   Begriffe.
2. [BDStyler installieren](02-installing.md): Windows, macOS, Linux und ffmpeg, das BDStyler braucht.
3. [Ihre erste Disc, Schritt für Schritt](03-first-disc.md): von Ihren Videos zur gebrannten Disc, in
   einem Durchgang.
4. [Das Fenster](04-the-window.md): die Werkzeugleiste, die Bereiche, die Ansicht Datei, jede
   Schaltfläche und der Import eines DVDStyler-Projekts.
5. [Videos und Titel](05-videos-and-titles.md): Videos hinzufügen, das Pop-up-Menü eines Titels, Kapitel,
   Tonspuren, Untertitel, Foto-Diashows.
6. [Menüs](06-menus.md): Hintergründe, Texte, Bilder, Formen, Musik, Farben, Layout.
7. [Schaltflächen](07-buttons.md): was eine Schaltfläche tut, wie sie aussieht und wie die
   Fernbedienung von einer zur nächsten springt.
8. [Die Disc am Bildschirm ausprobieren](08-trying-the-disc.md): die Simulation der Fernbedienung.
9. [Die Disc erstellen](09-making-the-disc.md): kompilieren und das Ergebnis prüfen.
10. [Brennen](10-burning.md): welche Discs Sie kaufen, der Brenner, sicheres Brennen, mehrere Kopien und
    das spätere Überprüfen einer Disc.
11. [Wenn etwas schiefgeht](11-troubleshooting.md): häufige Probleme und ihre Lösungen.
12. [BDStyler unter Android](12-android.md): eine Disc aus den Videos des Telefons und der
    Projekteditor.
13. [Glossar und Fragen](13-glossary-and-faq.md).

## Weitere Dokumente

* Das [Handbuch für Fortgeschrittene](../../advanced-guide/README.md) (auf Englisch) ist für alle, die
  genau wissen wollen, was auf die Disc kommt, BDStyler über die Befehlszeile steuern oder einstellen
  wollen, was die Oberfläche nicht zeigt.
* Die [Referenz](../../reference/README.md) (auf Englisch) listet jeden Befehl, jede Tastenkombination
  und jede Meldung der Prüfungen auf.
* Die [Startseite der Dokumentation](../../README.md) listet alles Übrige auf, auch die Dokumente für
  Entwickler.

## Konventionen

* **Fett** geschriebene Wörter sehen Sie so auf dem Bildschirm: eine Schaltfläche, eine Registerkarte,
  ein Menü, ein Feld.
* **Datei › Einstellungen** bedeutet: Klicken Sie auf **Datei** oben im Fenster, dann auf **Einstellungen**
  in der Liste links der [Ansicht Datei](04-the-window.md#die-ansicht-datei). **Ansicht › Raster** bedeutet:
  Klicken Sie auf **Ansicht** unten im Fenster, dann auf **Raster**.
* Tastenkombinationen sind für Windows und Linux angegeben (**Strg+S**). Auf einem Mac verwenden Sie
  **Cmd** (⌘), wo **Strg** steht.
