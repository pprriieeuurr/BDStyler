# 4. Das Fenster

![Das Fenster von BDStyler: oben das Menüband, links die Menüs und Titel, in der Mitte ein Menü in Bearbeitung und rechts die Eigenschaften der ausgewählten Schaltfläche](../../images/main-window.png)

Von oben nach unten und von links nach rechts enthält das Fenster:

1. die **Kopfzeile** in der Akzentfarbe: Speichern, Rückgängig und Wiederherstellen, den Projektnamen
   und ob er gespeichert ist, und das Feld **Befehl suchen**;
2. das **Menüband**: Registerkarten mit Befehlen, nach Aufgaben gruppiert;
3. den Bereich **Menüs und Titel**, links;
4. den **Editor**, in der Mitte: das Menü, an dem Sie arbeiten, so wie der Fernseher es zeigen wird;
5. den Bereich **Eigenschaften** oder **Titel**, rechts;
6. die **Statusleiste**, unten: Meldungen, die Schaltflächen für Bearbeiten und Simulation und den Zoom.

## Die Kopfzeile

* **Speichern** (das Diskettensymbol, **Strg+S**), **Rückgängig** (**Strg+Z**) und **Wiederherstellen**
  (**Strg+Y**; **Strg+Umschalt+Z** unter Linux).
* Der Projektname, gefolgt von einem Hinweis auf ungespeicherte Änderungen.
* **Befehl suchen** (**Alt+Q**): Geben Sie ein paar Buchstaben dessen ein, was Sie tun möchten
  („brennen“, „Palette“, „Raster“), und drücken Sie die **Eingabetaste**. So finden Sie jeden Befehl des
  Menübands.

## Das Menüband

Das Menüband hat acht Registerkarten. Ist das Fenster schmal, klappt eine Gruppe zu einer einzigen
Schaltfläche zusammen, die sie öffnet. **Strg+F1** blendet das Menüband aus, um dem Menü mehr Platz zu
lassen; erneut drücken, um es zurückzuholen. Der Wechsel der Registerkarte ist animiert, außer Ihr System
schaltet Animationen ab.

### Datei

**Datei** öffnet die **Ansicht Datei**, die das ganze Fenster einnimmt (drücken Sie **Esc** oder klicken
Sie auf **Zurück zum Projekt**, um zurückzukehren). Ihre Seiten:

* **Start**: die Vorlagen, um mit einem Klick ein Projekt zu beginnen, und Ihre letzten Projekte.
* **Neu**: alle Vorlagen mit ihrem Inhalt und ihren Farbvarianten; **Projekt anlegen** legt es an.
  **Vorlage importieren…** fügt eine Vorlage hinzu, die Ihnen jemand gegeben hat (eine
  `.bdtemplate`-Datei).
* **Öffnen**: Ihre letzten Projekte (höchstens zehn) und **Projekt öffnen…**.
* **Informationen**: das Projekt auf einen Blick: sein **Speicherort**, sein **Status**, sein
  **Disc-Typ**, sein **Volumename**, die Zahl seiner **Menüs** und **Titel** und **Projektordner
  öffnen**.
* **Hilfe**: die Hilfe-Links, wie auf der Registerkarte **Hilfe**.

Links unter den Seiten stehen die Befehle **Speichern**, **Speichern unter**, **Als Vorlage speichern**,
**Disc kompilieren**, **ISO-Abbild brennen**, **Disc diagnostizieren**, **Einstellungen** und
**Beenden**.

### Start

Die Befehle für jeden Tag:

| Gruppe | Befehle |
|---|---|
| **Zwischenablage** | **Einfügen**, **Ausschneiden**, **Kopieren**, **Duplizieren** |
| **Menüs** | **Neues Menü**, **Umbenennen**, **Löschen**, **Hauptmenü** (macht das geöffnete Menü zum Hauptmenü) |
| **Einfügen** | **Text**, **Bild**, **Form** (mit der Liste der Formen), **Schaltfläche** |
| **Anordnen** | **Ausrichten** (eine Liste von Ausrichtungen), **In den Vordergrund**, **In den Hintergrund**, **Eine Ebene nach vorne**, **Eine Ebene nach hinten** |
| **Bearbeiten** | **Alles markieren**, **Löschen** |
| **Videos** | **Videos hinzufügen** |
| **Disc** | **Kompilieren** |

### Einfügen

**Elemente** (**Text**, **Bild**, **Form**, **Schaltfläche**), **Menüs** (**Neues Menü**) und **Videos**
(**Videos hinzufügen**): alles, was dem Projekt etwas hinzufügt.

### Entwurf

| Gruppe | Befehle |
|---|---|
| **Hintergrund** | **Hintergrundfarbe**, **Hintergrundbild** |
| **Farben** | **Farbpalette**: eine Farbe überall ändern oder zu einer anderen Farbvariante der Vorlage wechseln |
| **Navigation** | **Automatische Navigation**: berechnet, zu welcher Schaltfläche die Pfeiltasten der Fernbedienung führen |
| **Menü** | **Umbenennen**, **Löschen**, **Hauptmenü** |

### Titel

| Gruppe | Befehle |
|---|---|
| **Videos** | **Videos hinzufügen**, **Leere Platzhalter entfernen** (die Titel noch ohne Video und die Schaltflächen, die zu ihnen führen) |
| **Ausgewählter Titel** | **Video auswählen**, **Erneut analysieren**, **Analysebericht**, **Umbenennen**, **Löschen** |

### Disc

| Gruppe | Befehle |
|---|---|
| **Erstellung** | **Kompilieren** (**Strg+Umschalt+B**), **Brennen** |
| **Prüfung** | **Diagnostizieren** |
| **Einstellungen** | **Einstellungen** |

### Ansicht

| Gruppe | Befehle |
|---|---|
| **Modi** | **Bearbeiten**, **Simulation** (**F5**) |
| **Anzeigen** | **Raster** (**Strg+'**), **Einrasten**, **Sicherheitsbereiche**, **Navigationslinks**, **Schaltflächennummern** |
| **Zustand der Schaltflächen** | **Normal**, **Ausgewählt**, **Aktiviert**: zeigt alle Schaltflächen des Menüs in diesem Zustand |
| **Zoom** | **Anpassen** (**Strg+0**), **Vergrößern**, **Verkleinern**, **100 %** (**Strg+1**) |
| **Bereiche** | **Menüs und Titel**, **Eigenschaften**, **Menüband reduzieren** (**Strg+F1**) |
| **Oberfläche** | **Akzentfarbe**, **Klassische Oberfläche (legacy)** |

### Hilfe

**Dokumentation** (**F1** unter Windows und Linux), **Neueste Version**, **Problem melden**,
**Protokollordner**, **Über BDStyler** und **Über Qt**. Siehe [Wenn etwas
schiefgeht](11-troubleshooting.md#hilfe-bekommen).

## Der Bereich Menüs und Titel

Links stehen zuerst die **Menüs** als nummerierte Bilder: Klicken Sie auf eines, um es im Editor zu
öffnen. Vor dem Namen des Hauptmenüs steht ein ★. Darunter die **Titel**: jeder mit seinem Symbol (✓, ↻,
✗, ? oder ○, erklärt in [Videos und Titel](05-videos-and-titles.md#die-analyse-eines-videos)), seiner
Länge und der Zahl seiner Kapitel. Klicken Sie auf einen Titel, um rechts den Bereich **Titel** zu sehen;
doppelklicken Sie auf einen Platzhalter (einen Titel ohne Video), um sein Video zu wählen.

## Der Editor

Das Menü wird in der Größe eines Blu-ray-Menüs gezeigt, 1920 × 1080 Pixel, verkleinert oder vergrößert,
damit es ins Fenster passt: Der Zoom ändert die Ansicht, nie das Menü. Klicken Sie auf ein Element, um es
auszuwählen; **Strg**+Klick wählt mehrere aus; ziehen Sie über einen leeren Teil des Menüs, um alles in
einem Rechteck auszuwählen. Ein Rechtsklick öffnet die Befehle, die für das Element unter der Maus
gelten. [Menüs](06-menus.md) erklärt alles, was Sie hier tun können.

## Der rechte Bereich

* **Eigenschaften**, wenn der Editor aktiv ist: die Eigenschaften des ausgewählten Elements (ein Text,
  ein Bild, eine Form, eine Schaltfläche) oder des Menüs selbst, wenn nichts ausgewählt ist.
* **Titel**, wenn im linken Bereich ein Titel ausgewählt ist.

## Die Statusleiste

Links Meldungen: was ein Befehl gerade getan hat, was die Simulation tut. Rechts: die Schaltflächen
**Bearbeiten** und **Simulation**, dann der Zoom: **−**, ein Schieberegler, **+** und die Schaltfläche,
die das Menü ans Fenster anpasst.

## Die klassische Oberfläche

![Die klassische Oberfläche mit demselben Projekt: eine Menüleiste, Symbolleisten, links der Projektbaum, das Menü in einer Registerkarte und rechts die Eigenschaften](../../images/legacy-window.png)

BDStyler bietet auch das Fenster seiner früheren Versionen: eine Menüleiste, Symbolleisten und seitliche
Bereiche (der Projektbaum, die Eigenschaften, der Titel). Wählen Sie es mit **Ansicht › Klassische
Oberfläche (legacy)** oder unter **Datei › Einstellungen**; zurück geht es mit **Ansicht › Moderne
Oberfläche**. Der Wechsel geschieht sofort: Das Projekt bleibt mit seinen ungespeicherten Änderungen und
seinem Rückgängig-Verlauf geöffnet.

Jeden Befehl gibt es in beiden Oberflächen. In der klassischen:

| Menü | Enthält |
|---|---|
| **Datei** | **Neues Projekt…**, **Öffnen…**, **Letzte Projekte**, **Speichern**, **Speichern unter…**, **Als Vorlage speichern…**, **Disc kompilieren…**, **Disc diagnostizieren…**, **ISO-Abbild brennen…**, **Beenden** |
| **Bearbeiten** | **Rückgängig**, **Wiederherstellen**, **Ausschneiden**, **Kopieren**, **Einfügen**, **Duplizieren**, **Löschen**, **Alles markieren**, **Ausrichten**, die vier Befehle der Stapelreihenfolge, **Einstellungen…** |
| **Menü** | **Neues Menü**, **Menü umbenennen…**, **Menü löschen**, **Als Hauptmenü festlegen**, **Hinzufügen** (Text, Bild, Form, Schaltfläche), **Hintergrund** (Farbe, Bild), **Farbpalette…**, **Automatische Navigation der Schaltflächen** |
| **Titel** | **Videos hinzufügen…**, **Leere Platzhalter entfernen** |
| **Ansicht** | der Zoom, **Raster**, **Einrasten**, **Sicherheitsbereiche**, **Navigationslinks**, **Schaltflächennummern**, die drei Zustände der Schaltflächen, **Simulationsmodus (Fernbedienung)**, die Bereiche, **Moderne Oberfläche** |
| **Hilfe** | **Online-Dokumentation**, **Neueste Version online**, **Problem melden…**, **Protokollordner öffnen**, **Über BDStyler**, **Über Qt** |

Die Befehle eines Titels (sein Video wählen, erneut analysieren, umbenennen, löschen) stehen im Menü, das
sich mit einem Rechtsklick auf den Titel im Projektbaum öffnet.

Die [Referenz der Befehle](../../reference/commands.md) (auf Englisch) listet jeden Befehl mit seinem
Platz in beiden Oberflächen und seiner Tastenkombination.

Weiter: [Videos und Titel](05-videos-and-titles.md).
