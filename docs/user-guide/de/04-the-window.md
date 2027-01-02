# 4. Das Fenster

![Das Fenster von BDStyler: oben die Titelleiste und die Werkzeugleiste, links die Menüs, Titel und Ebenen, in der Mitte ein Menü in Bearbeitung und rechts die Eigenschaften der ausgewählten Schaltfläche](../../images/de/main-window.webp)

BDStyler hat ein Fenster, unter Windows, Linux und macOS dasselbe (neu in Version 2.0, es ersetzt die
zwei Oberflächen von Version 1). Von oben nach unten und von links nach rechts enthält es:

1. die **Titelleiste**: den Projektnamen und ob er gespeichert ist, die Schaltfläche **Datei**, Speichern,
   Rückgängig und Wiederherstellen, den Umschalter **Bearbeiten** / **Simulation** und das Feld
   **Befehl suchen**;
2. die **Werkzeugleiste**: Elemente, Videos und Menüs hinzufügen, die Auswahl anordnen, sehen, wie voll
   die Disc werden darf, kompilieren und brennen;
3. den Bereich **Menüs und Titel**, links: die Menüs als Bilder, die Titel und die **Ebenenliste** des
   geöffneten Menüs;
4. den **Editor**, in der Mitte: das Menü, an dem Sie arbeiten, so wie der Fernseher es zeigen wird;
5. den Bereich **Eigenschaften**, rechts, mit seinen vier Registerkarten: **Eigenschaften**, **Titel**,
   **Navigation** und **Stil**;
6. die **Statusleiste**, unten: was als Nächstes zu tun ist, die Schaltfläche **Ansicht** und der Zoom.

Projekte, Vorlagen und Discs haben außerdem eine eigene Ansicht, die das ganze Fenster einnimmt, die
[Ansicht Datei](#die-ansicht-datei).

## Die Titelleiste

* Der Projektname, darunter **Gespeichert**, **Nicht gespeicherte Änderungen** oder **Noch nicht
  gespeichert**. Ein schmales Fenster hat für diese Zeile keinen Platz: Solange Änderungen nicht
  gespeichert sind, bleibt die Marke **Geändert**.
* **Datei** öffnet die [Ansicht Datei](#die-ansicht-datei).
* **Speichern** (das Diskettensymbol, **Strg+S**), **Rückgängig** (**Strg+Z**) und **Wiederherstellen**
  (**Strg+Y**; **Strg+Umschalt+Z** unter Linux und auf einem Mac).
* **Bearbeiten** und **Simulation**: die Disc am Bildschirm ausprobieren und dann zum Bearbeiten
  zurückkehren (**F5**; siehe [Die Disc ausprobieren](08-trying-the-disc.md)).
* **Befehl suchen** (**Alt+Q**, auf einem Mac **⌥Q**): Geben Sie ein paar Buchstaben dessen ein, was Sie tun
  möchten („brennen“, „Palette“, „Raster“), und drücken Sie die **Eingabetaste**. So finden Sie fast jeden
  Befehl von BDStyler, und die Liste zeigt die Tastenkürzel.

Unter Windows zeichnet BDStyler diese Leiste selbst, mit den Schaltflächen zum Minimieren, Maximieren und
Schließen des Fensters: Um das Fenster zu verschieben, ziehen Sie an einer leeren Stelle der Leiste. Wenn
Sie die Titelleiste von Windows vorziehen, haken Sie unter **Datei › Einstellungen** das Kästchen
**Titelleiste des Systems verwenden** an und starten Sie BDStyler neu. Unter Linux und macOS liegt die
Titelleiste des Systems über dieser. Wo das System seine Titelleiste zeichnet (unter Linux und macOS oder
unter Windows mit angehaktem Kästchen), zeigt sie den Projektnamen (und das Symbol, außer auf einem Mac),
und die Leiste von BDStyler wiederholt beides nicht. Auf einem Mac stehen die Befehle auch in der Menüleiste oben am
Bildschirm.

## Die Werkzeugleiste

| Gruppe | Befehle |
|---|---|
| **Hinzufügen** | **Text**, **Bild**, **Form** (in der Liste wählen), **Schaltfläche** |
| **Medien & Menüs** | **Videos hinzufügen**, **Neues Menü** |
| **Anordnen** | **Ausrichten** (eine Liste von Ausrichtungen und gleichmäßigen Abständen), **Vordergrund**, **Hintergrund**, **Ebene vor**, **Ebene zurück** (die [Stapelreihenfolge](06-menus.md#stapelreihenfolge) der Elemente), **Gruppieren**, **Gruppe lösen** |

Rechts stehen die [Größenanzeige](#die-größenanzeige), **Kompilieren** (**Strg+Umschalt+B**) und
**Brennen**, das anbietet, ein ISO-Abbild oder einen Disc-Ordner zu brennen ([Brennen](10-burning.md)).
Zeigen Sie mit der Maus auf eine Schaltfläche, um ihren Namen und ihre Tastenkombination zu lesen. In
einem schmalen Fenster behalten die Schaltflächen nur ihr Symbol, und die Befehle von **Anordnen** sammeln
sich in einer Schaltfläche; die Größenanzeige bleibt.

## Der Bereich Menüs und Titel

Der Bereich links hat drei Teile untereinander; ziehen Sie die Trennlinie zwischen zwei Teilen, um einem
mehr Platz zu geben.

* **Menüs**: jedes Menü als kleines nummeriertes Bild; in der Ecke des Bildes des Hauptmenüs steht ein ★. Klicken
  Sie auf eines, um es im Editor zu öffnen; die Schaltfläche **+** oder die Karte **Neues Menü** legt
  eines an. Ziehen Sie eines an eine andere Stelle, um die
  [Reihenfolge der Menüs zu ändern](06-menus.md#menüs-verwalten). Mit einem Rechtsklick auf ein Menü
  öffnen, umbenennen, duplizieren, verschieben oder löschen Sie es oder legen es als Hauptmenü fest.
* **Titel & Videos**: eine Zeile je Titel, mit einem farbigen Punkt (erklärt in [Videos und
  Titel](05-videos-and-titles.md#die-analyse-eines-videos)), ein paar Worten (wenn sein Video zu
  konvertieren, erzwungen kopiert oder unbrauchbar ist), seiner Länge und der Zahl seiner Kapitel; der
  Titel, der die Disc startet, sagt außerdem **startet die Disc**
  ([Wiedergabe](05-videos-and-titles.md#wiedergabe)), und einer mit einem
  [Pop-up-Menü](05-videos-and-titles.md#pop-up-menü) sagt **Pop-up-Menü**, mit einem kleinen Menüzeichen am
  Ende der Zeile (eine Zeile, die für alle ihre Wörter zu schmal ist, lässt jene weg, die schon die Zeichen am
  Ende oder die Form ihres Punkts ausdrücken); ein Platzhalter ohne Video zeigt
  **(auszuwählen)**, und ein Titel, der Fotos zeigt, sagt **Diashow**. Klicken Sie auf einen Titel, um rechts
  die Registerkarte **Titel** zu sehen; doppelklicken Sie auf einen Platzhalter, um sein Video zu wählen; ein
  Rechtsklick auf einen Titel öffnet seine Befehle (sein Video wählen, oder Fotos für einen Platzhalter,
  erneut analysieren, umbenennen, löschen, beim Start der Disc abspielen, sein Pop-up-Menü erstellen,
  bearbeiten oder entfernen). Über der Liste fügt eine Schaltfläche Videos hinzu, eine andere
  [einen leeren Platzhalter](05-videos-and-titles.md#einen-leeren-platzhalter-hinzufügen); ein Rechtsklick
  auf die Kopfzeile der Liste fügt eine
  [Diashow aus Fotos](05-videos-and-titles.md#foto-diashows-experimentell) hinzu (experimentell).
* **Ebenen**: eine Zeile für jedes Element des geöffneten Menüs, das vorderste oben, mit einem Auge, um es
  auszublenden, und einem Schloss, um es zu schützen, dann eine Zeile für den **Hintergrund** des Menüs.
  Die Schaltfläche mit dem Trichter filtert die Zeilen. Der [Abschnitt Ebenen von
  Menüs](06-menus.md#ebenen) erklärt alles darüber.

Die Schaltfläche **Ansicht** der Statusleiste blendet den ganzen Bereich (**Bereich für Menüs und Titel**)
oder nur die Ebenen (**Ebenenbereich**) ein oder aus.

## Der Editor

Das Menü wird in der Größe eines Blu-ray-Menüs gezeigt, 1920 × 1080 Pixel (1280 × 720 bei einer
720p-Disc, einem experimentellen Format), verkleinert oder vergrößert, damit es ins Fenster
passt: Der Zoom ändert die Ansicht, nie das Menü. Klicken Sie auf ein Element, um es auszuwählen;
**Strg**+Klick oder **Umschalt**+Klick wählt mehrere aus; ziehen Sie von einer leeren Stelle des Menüs oder
von einem gesperrten Element aus, um die Elemente in einem Rechteck auszuwählen. Ein Rechtsklick öffnet die
Befehle, die für das Element unter der Maus gelten. [Menüs](06-menus.md) erklärt alles, was Sie hier tun
können. Sie können auch Dateien aus Ihrem Dateimanager auf das Fenster ziehen: Videos werden zu Titeln, und
ein auf dem Menü abgelegtes Bild wird zu einem Bild des Menüs.

## Der Bereich Eigenschaften

Der Bereich rechts zeigt in vier Registerkarten, woran Sie gerade arbeiten:

* **Eigenschaften**: das ausgewählte Element (sein Text oder seine Beschriftung, seine Position und Größe,
  was eine Schaltfläche tut); sind mehrere Elemente ausgewählt, die
  [Position und Größe der Auswahl](06-menus.md#die-größe-mehrerer-elemente-auf-einmal-ändern); ist nichts
  ausgewählt, das Menü selbst: sein Name, sein Hintergrund, seine Musik und ein kurzer Abschnitt
  **Informationen**.
* **Titel**: der im linken Bereich ausgewählte Titel ([Videos und
  Titel](05-videos-and-titles.md#die-registerkarte-titel)).
* **Navigation**: wohin die Pfeiltasten der Fernbedienung von der ausgewählten Schaltfläche führen
  ([Schaltflächen](07-buttons.md#zwischen-schaltflächen-wechseln-die-navigation)).
* **Stil**: Schriften, Farben und Konturen und das Aussehen einer Schaltfläche; sind mehrere Elemente
  ausgewählt, [die aller zusammen](06-menus.md#der-stil-mehrerer-elemente-auf-einmal); ist nichts ausgewählt,
  die Farben des Projekts.

Jede Registerkarte besteht aus Abschnitten: Klicken Sie auf die Überschrift eines Abschnitts, um ihn
einzuklappen, und erneut, um ihn zu öffnen. Ein Klick auf einen Titel im linken Bereich öffnet die
Registerkarte **Titel**; wählen Sie ein Element des Menüs aus, kommen dessen **Eigenschaften** zurück.

Das Mausrad scrollt eine Registerkarte und lässt die Listen, Zahlenfelder und Schieberegler, über die der
Mauszeiger läuft, unverändert. Um einen Wert mit dem Mausrad zu ändern, klicken Sie zuerst sein
Steuerelement an.

Der Abschnitt **Informationen** eines Menüs sagt auch, ob die Disc erstellt werden kann:
**Blu-ray-Prüfung: bereit** oder **Blu-ray-Prüfung: Korrektur nötig**, und **Details ›** listet auf, was zu
korrigieren ist, sowie die Warnungen. Solange das Projekt noch keinen Titel hat, steht dort nur
**Blu-ray-Prüfung: noch kein Titel**.

## Die Statusleiste

Links steht, worauf die Disc noch wartet (zum Beispiel **1 Videoplatzhalter zu füllen • Ziehen Sie Ihre
Videos in das Fenster**, und nichts mehr, sobald jedes Video an seinem Platz ist), für einen Augenblick
ersetzt durch Meldungen: was ein Befehl gerade getan hat oder was eine Taste in der Simulation bewirkt hat.
Weiter rechts steht, welches Menü geöffnet ist, wenn es mehrere gibt (**Menü 1 von 2** oder
**Pop-up-Menü von „Film“**), wie viele Elemente ausgewählt sind und wo sich die Maus auf dem Menü befindet. Dann kommen die Schaltfläche **Ansicht** und der Zoom (**−**, ein
Schieberegler, **+**, der Prozentwert und die Schaltfläche, die das Menü ans Fenster anpasst,
**Strg+0**).

**Ansicht** öffnet die Optionen des Editors:

* **Raster** (**Strg+'**), **Einrasten**, **Sicherheitsbereiche**, **Navigationslinks**,
  **Schaltflächennummern**, **Lineale und Hilfslinien** (**Strg+R**), **Hilfslinien löschen** und
  **Rasterweite**: Hilfen zum Platzieren, die nie gebrannt werden
  ([Menüs](06-menus.md#raster-einrasten-und-sicherheitsbereiche));
* **Normalzustand**, **Ausgewählter Zustand**, **Aktivierter Zustand**: zeigt alle Schaltflächen des Menüs
  in diesem Zustand;
* **100 %** (**Strg+1**): das Menü in voller Größe;
* **Bereich für Menüs und Titel**, **Ebenenbereich**, **Eigenschaftenbereich**: ein- oder ausblenden;
* **Akzentfarbe**: die Farbe der eigenen Fenster von BDStyler (nie die Ihrer Disc);
* **Darstellung**: dunkel, hell oder die des Systems.

## Die Größenanzeige

Die **Größenanzeige** in der Werkzeugleiste sagt Ihnen schon während der Arbeit, wie voll die Disc werden
darf, ohne dass Sie das Fenster **Disc kompilieren** öffnen müssen. Sie zeigt zum Beispiel
**Disc: BD-25 (1080p)** und rechts **≤ 18,4 GB / 25,0 GB**, über einem Balken: Auf einer BD-25, mit Video
in 1080p (oder in einem anderen Format der Disc), darf die Disc *bis zu* 18,4 GB ihrer 25 GB belegen. Sie
folgt Ihrem Tun einen Augenblick nach Ihrer letzten Änderung: einen Titel hinzufügen oder löschen, ein
Video analysieren, Musik oder ein Video für ein Menü wählen, die
[Dauer eines Menüs](06-menus.md#die-dauer-eines-menüs), die Disc oder das Video ändern.

* **Die Größe ist eine Obergrenze, nie ein Versprechen.** Bevor die Videos umgewandelt sind, kann BDStyler
  nicht wissen, wie viel Platz sie brauchen werden. Bei **Standardqualität** und **Hoher Qualität**
  rechnet es jeden Film mit der höchsten Rate, die Blu-ray erlaubt (40 Mbit/s; 16 Mbit/s bei einer
  [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell)); die tatsächliche Disc ist meist
  viel kleiner. Der Preis dieser Vorsicht: Schon etwa 75 Minuten Video erscheinen als mehr, als eine BD-25
  fassen *darf* (etwa 35 Minuten als mehr, als eine DVD-5 fassen darf). Deshalb steht im Text **≤** und ist
  der Balken **schraffiert**. Ein Menü mit einem
  [Video dahinter](06-menus.md#ein-video-hinter-einem-menü) wird mit dem Platz gerechnet, den sein Clip
  höchstens belegen kann. Mit **An die Disc angepasst** werden die Videos mit der durchschnittlichen Rate
  umgewandelt, die so berechnet wird, dass sie die Disc füllt: Die angezeigte Größe ist die der so
  berechneten Disc, und der Balken ist voll ausgefüllt.
* **Die Farbe** des Balkens sagt, wie viel von der Disc das ist. Die **Akzentfarbe** von BDStyler (Blau,
  wenn Sie keine andere gewählt haben): bis zu 90 % ihres Platzes. **Bernstein**: über 90 % — bisher wurde
  noch keine bis zur Kapazitätsgrenze gefüllte Disc gebrannt (siehe [Kompatibilität und
  Grenzen](../../advanced-guide/10-compatibility-and-limits.md#burning), auf Englisch), lassen Sie also
  etwas Spielraum —, oder mehr, als die gewählte Disc fasst, aber weniger als eine zweischichtige Disc
  derselben Art (BD-50, DVD-9). **Rot**: Selbst diese zweischichtige Disc fasst es vielleicht nicht. Ein an
  eine Disc angepasstes Video, das sie füllt, belegt etwa 97 % von ihr, erscheint also bernsteinfarben.
* **—** anstelle der Größe, mit leerem Balken: BDStyler hat noch keine Zahl. Zeigen Sie mit der Maus auf
  die Anzeige, um den Grund zu sehen: Ein Titel wurde nicht analysiert (**Erneut analysieren**), die Länge
  der Musik eines Menüs ist nicht bekannt, oder das Projekt kann noch nicht kompiliert werden (ein Titel
  ohne Video, ein Menü ohne Schaltfläche …): Der Tooltip nennt das erste Problem.
* **Der Tooltip** sagt all das in Worten: die Größe, wie die Videos umgewandelt werden, was **An die Disc
  angepasst** ergäbe, wenn die Größe zu viel sein könnte (seine durchschnittliche Rate), eine Warnung,
  wenn diese Rate für hohe Auflösung zu niedrig ist, und den Hinweis auf eine fast volle Disc. Die ersten
  Zeilen sind die der **Prüfungen** des Fensters **Disc kompilieren** ([Die Disc
  erstellen](09-making-the-disc.md#die-prüfungen)).

**Klicken Sie auf die Anzeige**, um den **Disc-Typ** (**BD-25**, **BD-50** oder, seit 2.6.0,
**DVD-5 AVCHD** und **DVD-9 AVCHD**,
[experimentelle Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell)) und die
**Videoqualität** (**Standardqualität**, **Hohe Qualität** oder **An die Disc angepasst**) zu wählen, ohne
das Fenster zu öffnen: Die Zahl ändert sich sofort. Jede Wahl ist ein Schritt, den **Rückgängig**
zurücknimmt. Die Anzeige ist ausgegraut, mit dem Grund in ihrem Tooltip, solange das Fenster **Disc
kompilieren** geöffnet ist: Schließen Sie das Fenster, um die Disc zu ändern.

Die Anzeige zählt eine Disc so, wie sie wirklich geschrieben wird, nicht wie eine im **Entwurfsmodus**.

## Die Ansicht Datei

**Datei** in der Titelleiste öffnet die **Ansicht Datei**, die das ganze Fenster einnimmt; der Pfeil oben
links oder **Esc** bringt das Projekt zurück. Startet BDStyler, ohne ein Projekt öffnen zu müssen, zeigt
es deren Seite **Start**. Die Liste links enthält:

* **Start**: die ersten Vorlagen, um mit einem Klick ein neues Projekt zu beginnen, und Ihre letzten
  Projekte.
* **Neu** (**Strg+N**): alle Vorlagen mit ihrem Inhalt und ihren Farbvarianten; wählen Sie eine und klicken
  Sie auf **Projekt anlegen**. Das Feld oben durchsucht die Vorlagen. Hat das offene Projekt Videos (oder
  Platzhalter zu füllen), gibt **Auf offenes Projekt anwenden** ihm stattdessen die Menüs der gewählten
  Vorlage ([so geht es](06-menus.md#ihrem-projekt-die-menüs-einer-vorlage-geben)). **Vorlage importieren…**
  fügt eine Vorlage hinzu, die Ihnen jemand gegeben hat (eine `.bdtemplate`-Datei); Ihre eigenen Vorlagen
  lassen sich hier exportieren, umbenennen und löschen.
* **Öffnen**: **Projekt öffnen…**, **DVDStyler-Projekt importieren…** (experimentell,
  [weiter unten](#ein-dvdstyler-projekt-importieren-experimentell)) und Ihre letzten Projekte (höchstens
  zehn).
* unter **Projekt & Disc**: **Informationen** (das geöffnete Projekt und die Disc, die daraus entsteht:
  Speicherort, Status, Disc-Typ, Volumename, was die Disc zuerst abspielt (**Beim Start der Disc**: das
  Hauptmenü oder ein Titel), Menüs, Titel … und **Projektordner öffnen**), **Speichern**, **Speichern
  unter** und **Als Vorlage speichern**;
* unter **Disc**: **Disc kompilieren**, **ISO-Abbild brennen**, **Disc-Ordner brennen** und
  **Disc diagnostizieren**.
* unten: **Einstellungen**, **Hilfe** (die Version von BDStyler und die Hilfe-Links: siehe [Hilfe
  bekommen](11-troubleshooting.md#hilfe-bekommen)) und **Beenden**.

Die [Referenz der Befehle](../../reference/commands.md) (auf Englisch) listet jeden Befehl mit seinem
Platz und seiner Tastenkombination.

## Ein DVDStyler-Projekt importieren (experimentell)

Haben Sie mit **DVDStyler** eine DVD erstellt, kann BDStyler aus seinem Projekt, einer `.dvds`-Datei, eine
Blu-ray-Disc beginnen (neu in 2.11.0, nur auf einem Computer). Das ist **experimentell: Es wurde noch nie mit
einem Projekt ausprobiert, das DVDStyler selbst erstellt hat**, und keine so erstellte Disc wurde auf einem
Player ausprobiert.

1. Klicken Sie auf **Datei**, dann auf **Öffnen**, dann auf **DVDStyler-Projekt importieren…** (auch über
   **Befehl suchen** und auf einem Mac im Menü **Datei**). BDStyler fragt zuerst, was mit den Änderungen des
   geöffneten Projekts geschehen soll.
2. Wählen Sie die `.dvds`-Datei. BDStyler sucht jede Datei dort, wo das Projekt sie angibt, dann neben der
   `.dvds`-Datei; für die, die es nicht findet, bietet es **In einem Ordner suchen…** oder **Ohne sie
   öffnen** an.
3. Es analysiert die Videos und öffnet dann das Ergebnis als neues Projekt. **Speichern Sie es**: Die
   `.dvds`-Datei wird nie geändert.
4. Ein Fenster listet auf, was nicht unverändert übernommen werden konnte. Lesen Sie es und prüfen Sie dann
   die Menüs, die Schaltflächen und die
   [Pfeiltasten zwischen ihnen](07-buttons.md#zwischen-schaltflächen-wechseln-die-navigation), bevor Sie
   brennen.

Übernommen werden die Videos und ihre Kapitel, die Untertiteldateien (SRT, ASS, SSA, WebVTT), die Menüs mit
ihrem Hintergrund, ihrer Musik, ihren Texten, Formen, Bildern und Schaltflächen sowie das, was die
Schaltflächen tun. Nicht übernommen werden unter anderem: Diashows, Schnitte und Ein- und Ausblendungen der
Videos, Skripte und die Einstellungen der DVD-Kodierung. Einzelheiten (auf Englisch):
[Dateien und Einstellungen](../../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental).

Weiter: [Videos und Titel](05-videos-and-titles.md).
