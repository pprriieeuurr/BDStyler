# 4. Das Fenster

![Das Fenster von BDStyler: oben das Menüband, links die Menüs und Titel, in der Mitte ein Menü in Bearbeitung und rechts die Eigenschaften der ausgewählten Schaltfläche](../../images/main-window.png)

Von oben nach unten und von links nach rechts enthält das Fenster:

1. die **Kopfzeile** in der Akzentfarbe: Speichern, Rückgängig und Wiederherstellen, den Projektnamen
   und ob er gespeichert ist, und das Feld **Befehl suchen**;
2. das **Menüband**: Registerkarten mit Befehlen, nach Aufgaben gruppiert;
3. den Bereich **Menüs und Titel**, links, mit der **Größenanzeige** über den Titeln und darunter der
   **Ebenenliste**: die Elemente des geöffneten Menüs, das vorderste oben;
4. den **Editor**, in der Mitte: das Menü, an dem Sie arbeiten, so wie der Fernseher es zeigen wird;
5. den Bereich **Eigenschaften** oder **Titel**, rechts;
6. die **Statusleiste**, unten: Meldungen, die **Größenanzeige**, die Schaltflächen für Bearbeiten und
   Simulation und den Zoom.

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

**Datei** öffnet die Ansicht **Datei**, die das ganze Fenster einnimmt (drücken Sie **Esc** oder klicken
Sie auf **Zurück zum Projekt**, um zurückzukehren). Ihre Seiten:

* **Start**: die Vorlagen, um mit einem Klick ein Projekt zu beginnen, und Ihre letzten Projekte.
* **Neu**: alle Vorlagen mit ihrem Inhalt und ihren Farbvarianten; **Projekt anlegen** legt es an.
  **Vorlage importieren…** fügt eine Vorlage hinzu, die Ihnen jemand gegeben hat (eine
  `.bdtemplate`-Datei).
* **Öffnen**: Ihre letzten Projekte (höchstens zehn) und **Projekt öffnen…**.
* **Informationen**: das Projekt auf einen Blick: sein **Speicherort**, sein **Status**, sein
  **Disc-Typ**, sein **Volumename**, was die Disc zuerst abspielt (**Beim Start der Disc**: das
  Hauptmenü oder ein Titel), die Zahl seiner **Menüs** und **Titel** und **Projektordner öffnen**.
* **Hilfe**: die Hilfe-Links, wie auf der Registerkarte **Hilfe**.

Links unter den Seiten stehen die Befehle **Speichern**, **Speichern unter**, **Als Vorlage speichern**,
**Disc kompilieren**, **ISO-Abbild brennen**, **Disc-Ordner brennen**, **Disc diagnostizieren**,
**Einstellungen** und **Beenden**.

### Start

Die Befehle für jeden Tag:

| Gruppe | Befehle |
|---|---|
| **Zwischenablage** | **Einfügen**, **Ausschneiden**, **Kopieren**, **Duplizieren** |
| **Menüs** | **Neues Menü**, **Umbenennen**, **Löschen**, **Hauptmenü** (macht das geöffnete Menü zum Hauptmenü) |
| **Einfügen** | **Text**, **Bild**, **Form** (mit der Liste der Formen), **Schaltfläche** |
| **Anordnen** | **Ausrichten** (eine Liste von Ausrichtungen), **In den Vordergrund**, **In den Hintergrund**, **Eine Ebene nach vorne**, **Eine Ebene nach hinten**, **Gruppieren**, **Gruppierung aufheben** |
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
| **Ausgewählter Titel** | **Video auswählen**, **Erneut analysieren**, **Analysebericht**, **Umbenennen**, **Löschen**, **Beim Start der Disc abspielen** (gedrückt beim Titel, der die Disc startet) |

### Disc

| Gruppe | Befehle |
|---|---|
| **Erstellung** | **Kompilieren** (**Strg+Umschalt+B**), **Abbild brennen**, **Ordner brennen** |
| **Prüfung** | **Diagnostizieren** |
| **Einstellungen** | **Einstellungen** |

### Ansicht

| Gruppe | Befehle |
|---|---|
| **Modi** | **Bearbeiten**, **Simulation** (**F5**) |
| **Anzeigen** | **Raster** (**Strg+'**), **Einrasten**, **Sicherheitsbereiche**, **Navigationslinks**, **Schaltflächennummern**, **Lineale und Hilfslinien** (**Strg+R**) |
| **Hilfslinien und Raster** | **Hilfslinien löschen**, **Rasterweite**: 5, 10, 20 oder 40 Pixel |
| **Zustand der Schaltflächen** | **Normal**, **Ausgewählt**, **Aktiviert**: zeigt alle Schaltflächen des Menüs in diesem Zustand |
| **Zoom** | **Anpassen** (**Strg+0**), **Vergrößern**, **Verkleinern**, **100 %** (**Strg+1**) |
| **Bereiche** | **Menüs und Titel**, **Ebenen**, **Eigenschaften**, **Menüband reduzieren** (**Strg+F1**) |
| **Oberfläche** | **Akzentfarbe**, **Klassische Oberfläche (legacy)** |

### Hilfe

**Dokumentation** (**F1** unter Windows und Linux), **Neueste Version**, **Problem melden**,
**Protokollordner**, **Über BDStyler** und **Über Qt**. Siehe [Wenn etwas
schiefgeht](11-troubleshooting.md#hilfe-bekommen).

## Der Bereich Menüs und Titel

Links stehen zuerst die **Menüs** als nummerierte Bilder: Klicken Sie auf eines, um es im Editor zu
öffnen. Vor dem Namen des Hauptmenüs steht ein ★. Darunter die **Titel**: jeder mit seinem Symbol (✓, ↻, ⚠,
✗, ? oder ○, erklärt in [Videos und Titel](05-videos-and-titles.md#die-analyse-eines-videos)), seiner
Länge und der Zahl seiner Kapitel; der Titel, der die Disc startet, sagt außerdem **startet die Disc**
([Abspielen](05-videos-and-titles.md#abspielen)). Klicken Sie auf einen Titel, um rechts den Bereich
**Titel** zu sehen; doppelklicken Sie auf einen Platzhalter (einen Titel ohne Video), um sein Video zu
wählen.

Über den Titeln sagt die **Größenanzeige**, wie voll die Disc werden darf
([weiter unten](#die-größenanzeige)).

Unter den Titeln hat die **Ebenenliste** eine Zeile für jedes Element des geöffneten Menüs, das vorderste
oben, mit einem Auge, um es auszublenden, und einem Schloss, um es zu schützen. Klicken Sie auf eine
Zeile, um das Element im Editor auszuwählen, doppelklicken Sie auf ihren Namen, um es umzubenennen, und
ziehen Sie sie, um ihren Platz im Stapel zu ändern. Der [Abschnitt Ebenen von Menüs](06-menus.md#ebenen)
erklärt alles darüber. **Ansicht › Bereiche › Ebenen** zeigt oder verbirgt sie; die Trennlinien zwischen
den drei Teilen des Bereichs lassen sich ziehen.

## Der Editor

Das Menü wird in der Größe eines Blu-ray-Menüs gezeigt, 1920 × 1080 Pixel (1280 × 720 bei einer
720p-Disc, einem experimentellen Format), verkleinert oder vergrößert, damit es ins Fenster
passt: Der Zoom ändert die Ansicht, nie das Menü. Klicken Sie auf ein Element, um es auszuwählen;
**Strg**+Klick wählt mehrere aus; ziehen Sie über einen leeren Teil des Menüs, um alles in einem
Rechteck auszuwählen. Ein Rechtsklick öffnet die Befehle, die für das Element unter der Maus
gelten. [Menüs](06-menus.md) erklärt alles, was Sie hier tun können.

## Der rechte Bereich

* **Eigenschaften**, wenn der Editor aktiv ist: die Eigenschaften des ausgewählten Elements (ein Text,
  ein Bild, eine Form, eine Schaltfläche) oder des Menüs selbst, wenn nichts ausgewählt ist.
* **Titel**, wenn im linken Bereich ein Titel ausgewählt ist.

## Die Statusleiste

Links Meldungen: was ein Befehl gerade getan hat, was die Simulation tut. Rechts: die
**Größenanzeige**, die Schaltflächen **Bearbeiten** und **Simulation**, dann der Zoom: **−**, ein
Schieberegler, **+** und die Schaltfläche, die das Menü ans Fenster anpasst.

## Die Größenanzeige

Die Größenanzeige sagt Ihnen schon während der Arbeit, wie voll die Disc werden darf, ohne dass Sie das
Fenster **Disc kompilieren** öffnen müssen. Sie finden sie zweimal, immer mit derselben Aussage: in der
Statusleiste und über der Liste der Titel (in der klassischen Oberfläche über dem Projektbaum). Sie lautet
zum Beispiel **≤ 18,4 GB / BD-25**: Die Disc darf *bis zu* 18,4 GB belegen, auf einer BD-25. Sie folgt
Ihrem Tun einen Augenblick nach Ihrer letzten Änderung: einen Titel hinzufügen oder löschen, ein Video
analysieren, Musik für ein Menü wählen, die Disc oder das Video ändern.

* **Die Größe ist eine Obergrenze, nie ein Versprechen.** Bevor die Videos umgewandelt sind, kann BDStyler
  nicht wissen, wie viel Platz sie brauchen werden. Bei **Standardqualität** und **Hoher Qualität**
  rechnet es jeden Film mit der höchsten Rate, die Blu-ray erlaubt (40 Mbit/s); die tatsächliche Disc ist
  meist viel kleiner. Der Preis dieser Vorsicht: Schon etwa 75 Minuten Video erscheinen als mehr, als eine
  BD-25 fassen *darf*. Deshalb steht im Text **≤** und ist der Balken **schraffiert**. Mit **An die Disc
  angepasst** werden die Videos mit der durchschnittlichen Rate umgewandelt, die so berechnet wird, dass
  sie die Disc füllt: Die angezeigte Größe ist die der so berechneten Disc, und der Balken ist voll
  ausgefüllt.
* **Die Farbe** sagt, wie viel von der Disc das ist. **Grün**: bis zu 90 % ihres Platzes. **Bernstein**:
  über 90 % — bisher wurde noch keine bis zur Kapazitätsgrenze gefüllte Disc gebrannt (siehe
  [Kompatibilität und Grenzen](../../advanced-guide/10-compatibility-and-limits.md#burning), auf
  Englisch), lassen Sie also etwas Spielraum —, oder mehr, als die gewählte Disc fasst, aber weniger als
  eine BD-50. **Rot**: Selbst eine BD-50 fasst es vielleicht nicht. Ein an eine Disc angepasstes Video, das sie füllt,
  belegt etwa 97 % von ihr, erscheint also bernsteinfarben.
* **Größe unbekannt**, mit leerem Balken: BDStyler hat noch keine Zahl. Zeigen Sie mit der Maus auf die
  Anzeige, um den Grund zu sehen: Ein Titel wurde nicht analysiert (**Erneut analysieren**), die Länge der
  Musik eines Menüs ist nicht bekannt, oder das Projekt kann noch nicht kompiliert werden (ein Titel ohne
  Video, ein Menü ohne Schaltfläche …): Der Tooltip nennt das erste Problem.
* **Der Tooltip** sagt all das in Worten: die Größe, wie die Videos umgewandelt werden, was **An die Disc
  angepasst** ergäbe, wenn die Größe zu viel sein könnte (seine durchschnittliche Rate), eine Warnung,
  wenn diese Rate für hohe Auflösung zu niedrig ist, und den Hinweis auf eine fast volle Disc. Die ersten
  Zeilen sind die der **Prüfungen** des Fensters **Disc kompilieren** ([Die Disc
  erstellen](09-making-the-disc.md#die-prüfungen)).

**Klicken Sie auf die Anzeige**, um den **Disc-Typ** (**BD-25** oder **BD-50**) und die **Videoqualität**
(**Standardqualität**, **Hohe Qualität** oder **An die Disc angepasst**) zu wählen, ohne das Fenster zu
öffnen: Die Zahl ändert sich sofort. Jede Wahl ist ein Schritt, den **Rückgängig** zurücknimmt. Die
Anzeige ist ausgegraut, mit dem Grund in ihrem Tooltip, solange das Fenster **Disc kompilieren** geöffnet
ist: Schließen Sie das Fenster, um die Disc zu ändern.

In einem schmalen Fenster oder in einer Sprache mit langen Wörtern hat die Statusleiste neben den
Ansichtsschaltflächen und dem Zoom keinen Platz für die Anzeige: Sie verschwindet aus der Leiste, statt
die anderen zu quetschen, und kommt zurück, wenn Sie das Fenster verbreitern. Die über den Titeln sagt
inzwischen dasselbe. Die Anzeige der Statusleiste weicht auch zurück, solange die Statusleiste eine Meldung zeigt, die sie
abschneiden würde, etwa die Tasten der Simulation, und ist wieder da, wenn die Meldung verschwindet.

Die Anzeige zählt eine Disc so, wie sie wirklich geschrieben wird, nicht wie eine im **Entwurfsmodus**.

## Die klassische Oberfläche

![Die klassische Oberfläche mit demselben Projekt: eine Menüleiste, Symbolleisten, links der Projektbaum, das Menü in einer Registerkarte und rechts die Eigenschaften](../../images/legacy-window.png)

BDStyler bietet auch das Fenster seiner früheren Versionen: eine Menüleiste, Symbolleisten und seitliche
Bereiche (der Projektbaum, die Ebenen, die Eigenschaften, der Titel). Die
[Größenanzeige](#die-größenanzeige) steht über dem Projektbaum und in der Statusleiste. Wählen Sie die
klassische Oberfläche mit **Ansicht › Klassische Oberfläche (legacy)** oder unter **Datei ›
Einstellungen**; zurück geht es mit **Ansicht › Moderne Oberfläche**. Der Wechsel geschieht sofort: Das
Projekt bleibt mit seinen ungespeicherten Änderungen und seinem Rückgängig-Verlauf geöffnet.

Jeden Befehl gibt es in beiden Oberflächen. In der klassischen:

| Menü | Enthält |
|---|---|
| **Datei** | **Neues Projekt…**, **Öffnen…**, **Letzte Projekte**, **Speichern**, **Speichern unter…**, **Als Vorlage speichern…**, **Disc kompilieren…**, **Disc diagnostizieren…**, **ISO-Abbild brennen…**, **Disc-Ordner brennen…**, **Beenden** |
| **Bearbeiten** | **Rückgängig**, **Wiederherstellen**, **Ausschneiden**, **Kopieren**, **Einfügen**, **Duplizieren**, **Löschen**, **Alles markieren**, **Ausrichten**, **Gruppieren**, **Gruppierung aufheben**, die vier Befehle der Stapelreihenfolge, **Einstellungen…** |
| **Menü** | **Neues Menü**, **Menü umbenennen…**, **Menü löschen**, **Als Hauptmenü festlegen**, **Hinzufügen** (Text, Bild, Form, Schaltfläche), **Hintergrund** (Farbe, Bild), **Farbpalette…**, **Automatische Navigation der Schaltflächen** |
| **Titel** | **Videos hinzufügen…**, **Leere Platzhalter entfernen** |
| **Ansicht** | der Zoom, **Raster**, **Einrasten**, **Sicherheitsbereiche**, **Navigationslinks**, **Schaltflächennummern**, **Lineale und Hilfslinien**, **Hilfslinien löschen**, **Rasterweite**, die drei Zustände der Schaltflächen, **Simulationsmodus (Fernbedienung)**, die Bereiche, **Moderne Oberfläche** |
| **Hilfe** | **Online-Dokumentation**, **Neueste Version online**, **Problem melden…**, **Protokollordner öffnen**, **Über BDStyler**, **Über Qt** |

Die Befehle eines Titels (sein Video wählen, erneut analysieren, umbenennen, löschen, beim Start der Disc
abspielen) stehen im Menü, das sich mit einem Rechtsklick auf den Titel im Projektbaum öffnet.

Die [Referenz der Befehle](../../reference/commands.md) (auf Englisch) listet jeden Befehl mit seinem
Platz in beiden Oberflächen und seiner Tastenkombination.

Weiter: [Videos und Titel](05-videos-and-titles.md).
