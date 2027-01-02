# 7. Schaltflächen

Eine Schaltfläche macht ein Menü interaktiv: Der Zuschauer hebt sie mit den Pfeiltasten der
Fernbedienung hervor und bestätigt sie mit **OK**. Jede Schaltfläche hat ein **Aussehen** (in drei
Zuständen), eine oder mehrere **Aktionen** und **Nachbarn** (zu welcher Schaltfläche jede Pfeiltaste
führt).

Fügen Sie eine mit **Schaltfläche** in der Werkzeugleiste (oder **B**) hinzu. Ihre Eigenschaften füllen den
rechten Bereich: Beschriftung und Aktionen auf der Registerkarte **Eigenschaften**, das Aussehen auf der
Registerkarte **Stil**, die Pfeiltasten auf der Registerkarte **Navigation**.

## Beschriftung und Schriftart

* **Beschriftung** (Registerkarte **Eigenschaften**): der Text auf der Schaltfläche, etwa „Abspielen“ oder
  „Kapitel 3“.
* **Schriftart**, **Größe**, **Fett**, **Kursiv** (Registerkarte **Stil**): wie bei einem Text.

### Kontur und Schatten der Beschriftung

Mit den Abschnitten **Textkontur** und **Textschatten** der Registerkarte **Stil**, unter der Schriftart, bleibt
eine Beschriftung auf einem Foto oder einem Video hinter dem Menü lesbar. Sie werden wie bei einem Text
eingestellt ([Texte](06-menus.md#texte), [Schatten](06-menus.md#schatten)) und gelten für alle drei Zustände.
Die Buchstaben behalten ihre Größe, ihren Platz und ihre Zeilen.

* Sie gehören zu den drei Bildern der Schaltfläche: Was über die Schaltfläche hinausginge (ihren Kasten, mit
  der Fläche eines [vom Bild getrennten Textes](#text-getrennt-vom-bild)), wird abgeschnitten. Für eine breite
  Kontur oder einen weit versetzten Schatten braucht die Schaltfläche Platz um ihre Buchstaben.
* Ihre Farben gehören zu den 254, die sich die Schaltflächen eines Menüs teilen: Ein weicher Schatten fügt
  Abstufungen hinzu.
* Neue Schaltflächen, die Vorlagen und die fertigen Pop-up-Menüs haben keine, solange Sie sie nicht
  einschalten; ein erzeugtes Kapitelmenü übernimmt die der Schaltfläche, deren Aussehen es bekommt. Ein
  Pop-up-Menü, das BDStyler von selbst neu erstellt, behält Ihre; **Pop-up-Menü neu erstellen** beginnt ohne
  sie.
* Die **Android**-App stellt sie ebenfalls ein. **Auf keinem Standalone-Player erprobt.**

## Das Aussehen, in drei Zuständen

Eine Schaltfläche wird dreimal gezeichnet, denn der Zuschauer muss sehen, wo die Hervorhebung ist:

* **Normal**: die Schaltfläche, wenn sie nicht hervorgehoben ist;
* **Ausgewählt**: die von den Pfeiltasten hervorgehobene Schaltfläche;
* **Aktiviert**: die Schaltfläche in dem Moment, in dem **OK** gedrückt wird, bevor ihre Aktion
  geschieht.

Der Abschnitt **Aussehen (3 Zustände)** der Registerkarte **Stil** hat für jeden Zustand eine Registerkarte
mit:

* **Hintergrund**: die Farbe innerhalb der Schaltfläche (ganz transparent für eine Schaltfläche, die nur
  aus Text besteht);
* **Rahmen** und **Stärke**: die Umrandung;
* **Text**: die Farbe der Beschriftung.

**Eckenradius** rundet die Ecken eines Rechtecks oder einer Sprechblase ab, für alle drei Zustände (siehe
[Die Form einer Schaltfläche](#die-form-einer-schaltfläche)). Um alle Schaltflächen des Menüs in einem
Zustand zu sehen, verwenden Sie **Ansicht** unten im Fenster: **Normalzustand**, **Ausgewählter Zustand**
oder **Aktivierter Zustand**.

Um mehreren Schaltflächen auf einmal dieselbe Schrift und dasselbe Aussehen zu geben, wählen Sie alle aus
([der Stil mehrerer Elemente](06-menus.md#der-stil-mehrerer-elemente-auf-einmal)).

> [!TIP]
> Lassen Sie den Zustand **Ausgewählt** deutlich hervortreten: eine andere Hintergrundfarbe oder ein
> dicker Rahmen. Auf einem Fernseher, vom Sofa aus gesehen, fällt eine dezente Änderung nicht auf.

## Die Form einer Schaltfläche

Mit **Form** (seit 2.3.0), oben im Abschnitt **Aussehen (3 Zustände)** der Registerkarte **Stil**, bekommt eine
Schaltfläche eine der fünfzehn [Formen der Dekorationen](06-menus.md#formen): Rechteck (voreingestellt, wie
bisher), Ellipse, Dreieck, Raute, Stern, Herz, Pfeil, Sprechblase und die anderen. Eine Schaltfläche hat **eine
einzige Form für ihre drei Zustände**: Von Zustand zu Zustand ändern sich die Farben, der Rahmen und das Bild.
Jede Wahl ist ein Schritt für **Strg+Z**.

* **Hintergrund**, **Rahmen** und ein [Bild](#bilder-auf-einer-schaltfläche) folgen dem Umriss, und das Bild
  wird an ihm beschnitten. Eine [Video-Miniatur](#video-miniaturen) sitzt innerhalb der Form, wo sie viel
  kleiner sein kann als in einem Rechteck, vor allem in einer schmalen Form wie einem Dreieck oder einem
  Kreuz: Machen Sie die Schaltfläche größer, um sie zu sehen.
* Die **Beschriftung** behält die Breite, die sie in einem Rechteck hat, und steht dort, wo die Form am
  meisten Platz lässt. In einer Form, die sich verjüngt, wie Dreieck, Raute oder Stern, ragt eine lange
  Beschriftung über den Umriss hinaus auf das Menü: Machen Sie die Schaltfläche größer oder die Schrift
  kleiner.
* Der **Eckenradius** rundet nur die Ecken eines **Rechtecks** und einer **Sprechblase** ab; bei den anderen
  Formen ist er ausgegraut.
* Für die Disc bleibt eine Schaltfläche ihr ganzer **Kasten**, das Rechteck, das sie umschließt: Halten Sie
  die Kästen zweier Schaltflächen auseinander, auch wenn sich ihre Formen nicht berühren. Steht ihr
  [Text getrennt vom Bild](#text-getrennt-vom-bild), umschließt dieser Kasten beides.
* Die **Android**-Anwendung zeigt eine am Computer gewählte Form und behält sie, kann aber keine wählen.

Formen auf Schaltflächen sind **noch auf keinem Player erprobt**.

## Bilder auf einer Schaltfläche

Statt einer einfarbigen Fläche kann eine Schaltfläche ein Bild zeigen: eine Illustration, ein Foto, ein
Symbol. Es wird im Abschnitt **Aussehen (3 Zustände)** der Registerkarte **Stil** gewählt, mit denselben
Dateitypen wie ein Standbild des Menüs (PNG, JPEG, BMP, GIF, WebP oder TIFF). Eine Schaltfläche ohne Bild
zeigt ihre einfarbige Fläche, wie zuvor.

* **Bild für alle drei Zustände** (über den Registerkarten der Zustände): ein Bild für die Schaltfläche, in
  ihren drei Zuständen. **…** wählt die Datei, **×** entfernt sie, und das Feld nimmt auch einen
  eingetippten oder eingefügten Pfad an. Darunter sagt **Skalierung**, wie das Bild die Schaltfläche
  füllt: **Füllen (beschneiden)** (die Voreinstellung) bedeckt sie und schneidet ab, was überragt,
  **Einpassen** zeigt das ganze Bild und lässt den Hintergrund um es herum sichtbar, und **Strecken**
  gibt ihm die Form der Schaltfläche.
* **Bild**, unten auf jeder Registerkarte der Zustände (**Normal**, **Ausgewählt**, **Aktiviert**): ein
  Bild für diesen Zustand allein, das dieser Zustand **statt** des Bildes für alle drei Zustände zeigt.
  Bleibt es leer, zeigt der Zustand das Bild für alle drei Zustände oder keines, wenn es keines gibt.

Jede Wahl, Änderung oder Entfernung ist ein Schritt für **Strg+Z**. Das Bild erscheint sofort im Editor,
in dem Zustand, den Sie mit **Ansicht** unten im Fenster gewählt haben.

So wird gezeichnet, von hinten nach vorn: die Farbe **Hintergrund** des Zustands, das Bild, der **Rahmen**,
dann die **Beschriftung**. Daraus folgt:

* Das Bild füllt die ganze Schaltfläche, den Rahmen eingeschlossen, und wird am Umriss der Schaltfläche
  abgeschnitten (an ihren runden Ecken, bei einem Rechteck);
* der **Hintergrund** ist die Platte hinter dem Bild: Er scheint dort durch, wo das Bild transparent ist,
  und durch das Bild hindurch, wo es durchscheinend ist. Soll ein Bild für sich allein stehen, machen Sie
  den Hintergrund ganz transparent;
* die **Beschriftung** bleibt über dem Bild. Lassen Sie sie leer für eine Illustration, die ihren eigenen
  Text trägt, oder wählen Sie eine **Text**-Farbe, die auf dem Bild lesbar ist;
* bei einem Bild für alle drei Zustände unterscheiden sich die Zustände durch das, was darüber gezeichnet
  wird: ein durchscheinender **Hintergrund**, ein dicker **Rahmen** in einer klaren Farbe bei
  **Ausgewählt**, die Farbe des Textes. Oder geben Sie dem Zustand **Ausgewählt** ein eigenes Bild.

> [!WARNING]
> Ein Bild, das beim Erstellen der Disc nicht mehr da ist (verschoben, gelöscht) oder das nicht gelesen
> werden kann, lässt in diesem Zustand das einfache Rechteck übrig: den Hintergrund, den Rahmen und die
> Beschriftung, ohne ein Zeichen darauf. Das Fenster **Disc kompilieren** warnt davor, mit Nennung des
> Menüs, der Schaltfläche und der Datei, noch bevor etwas kodiert wird, und die Disc wird trotzdem
> erstellt. Im Editor erscheint das einfache Rechteck sofort.

> [!NOTE]
> Die Schaltflächen eines Menüs teilen sich insgesamt **254 Farben**. Ein Bild aus wenigen einfarbigen
> Flächen behält sie; ein Foto wird auf die übrigen Farben reduziert, kann also dort, wo es ausblendet,
> **Streifen** zeigen, und viele Schaltflächen mit vielen Fotos machen die Reduzierung für alle gröber.
> Ein Bild wird außerdem auf die Größe der Schaltfläche verkleinert, sodass ein sehr großes Foto auf der
> Disc nicht mehr wiegt als ein kleines. Bilder auf Schaltflächen sind **noch nicht auf einem Player
> getestet**: Erstellen Sie zuerst eine wiederbeschreibbare Disc oder einen Ordner
> ([Die Disc erstellen](09-making-the-disc.md)) und probieren Sie sie auf Ihrem Player aus.

[Wie das Bild gezeichnet und auf die Disc geschrieben wird](../../advanced-guide/04-menus-in-depth.md#the-picture-of-a-button)
(auf Englisch).

## Was eine Schaltfläche tut: ihre Aktionen

Der Abschnitt **Aktionen beim Bestätigen** der Registerkarte **Eigenschaften** listet, was geschieht, wenn
der Zuschauer **OK** drückt. Die Schaltfläche **+** (**Aktion hinzufügen**) fügt eine hinzu; wählen Sie für
jede Aktion ihre Art:

| Aktion | Bewirkt | Einstellungen |
|---|---|---|
| **Keine Aktion** | nichts | |
| **Titel abspielen** | spielt einen Titel von Anfang an ab | **Titel** |
| **Titel nacheinander abspielen** | spielt mehrere Titel, einen nach dem anderen ([weiter unten](#titel-nacheinander-abspielen)) | **Nacheinander abgespielte Titel** |
| **Zu einem Menü wechseln** | zeigt ein Menü | **Menü**; **(Hauptmenü)** folgt dem Hauptmenü, auch wenn Sie es später ändern |
| **Ab einem Kapitel abspielen** | spielt einen Titel ab einem seiner Kapitel ab | **Titel**, **Kapitel** |
| **Wiedergabe fortsetzen** (experimentell) | kehrt zu dem verlassenen Video zurück, an die Stelle, an der es war ([weiter unten](#die-fortsetzen-schaltfläche-experimentell)) | keine |
| **Tonspur wählen** | wechselt die Tonspur | **Auswahl nach**: ihre Nummer auf der Disc oder ihre [Sprache](#nach-sprache-auswählen) |
| **Untertitel wählen** | zeigt eine Untertitelspur oder keine | **Auswahl nach**: ihre Nummer (oder **Aus**) oder ihre [Sprache](#nach-sprache-auswählen) |

Eine Schaltfläche kann Aktionen kombinieren: **Tonspur wählen** 2, dann **Untertitel wählen** 1, dann
**Titel abspielen**: Der Zuschauer bekommt den Film in der zweiten Sprache mit den ersten Untertiteln.
Die Reihenfolge der Liste spielt für die Einstellungen keine Rolle, aber:

* eine Schaltfläche macht **einen einzigen Sprung**: Nur das erste **Abspielen**, **Wechseln** oder
  **Wiedergabe fortsetzen** wird behalten, und die Prüfungen sagen es, wenn es mehr gibt;
* die Spurnummern sind die der Spalte **Disc** auf der
  [Registerkarte Titel](05-videos-and-titles.md#tonspuren).

**Nach oben**, **Nach unten** und **Aktion löschen** ordnen Aktionen neu und entfernen sie. BDStyler fasst
die Aktionen einer Schaltfläche in einem Satz zusammen, etwa „Tonspur 2 wählen dann Titel „Film“
abspielen“.

### Titel nacheinander abspielen

Neu in 2.11.0. Eine Schaltfläche kann mehrere Titel nacheinander abspielen, ohne dazwischen zum Menü
zurückzukehren: die Folgen eines Abends oder die Momente einer Hochzeit.

1. Wählen Sie die Schaltfläche aus. Klicken Sie bei **Aktionen beim Bestätigen** auf **+** und wählen Sie bei
   **Aktion** den Eintrag **Titel nacheinander abspielen**.
2. Die Liste **Nacheinander abgespielte Titel** zeigt alle Titel des Projekts, jeden mit einem Kästchen. Bei
   einer neuen Aktion sind alle angehakt, in der Reihenfolge des Projekts; die angehakten sind in der
   Reihenfolge nummeriert, in der sie abgespielt werden.
3. Entfernen Sie das Häkchen bei den Titeln, die Sie nicht möchten. Um die Reihenfolge zu ändern, verwenden
   Sie die Pfeile **Titel nach oben verschieben** und **Titel nach unten verschieben**.

Auf der Disc:

* Der erste Titel der Reihe startet sofort, und auf jeden Titel folgt der nächste;
* nach dem letzten tut die Disc, was dieser Titel bei **Am Ende** sagt (meist zurück zum Menü). Das **Am
  Ende** der Titel davor wird während der Reihe nicht befolgt;
* ein Titel, den seine eigene Schaltfläche startet, folgt weiterhin seinem eigenen **Am Ende**: Wählen Sie
  dort das Menü, wenn „Folge 3“ allein nicht mit Folge 4 weitermachen soll;
* die Wahl von Ton und Untertiteln derselben Schaltfläche gilt für alle Titel der Reihe;
* im [Pop-up-Menü](05-videos-and-titles.md#pop-up-menü) setzt eine Schaltfläche, die im laufenden Titel
  bleibt (ein Kapitel oder sein Anfang), die Reihe fort; eine Schaltfläche, die ein anderes Video startet,
  beendet sie.

Nur eine Schaltfläche kann eine Reihe starten (weder das Ende eines Titels noch der Start der Disc). Eine
Reihe enthält mindestens einen Titel und jeden Titel nur einmal. **Noch auf keinem Player ausprobiert.**

Die Vorlagen **Serie**, **Hochzeit**, **Reise** und **Baby** verwenden das: Jeder Titel kehrt an seinem Ende
zum Menü zurück, und eine Schaltfläche **Alle abspielen** (**Die ganze Reise** bei Reise) spielt sie
nacheinander. Bei einem Projekt, das vor 2.11.0 aus einer dieser Vorlagen erstellt wurde, sind die Titel
weiterhin durch **Am Ende** aneinandergereiht: Um das zu ändern, wählen Sie bei jedem **Am Ende** das Menü und
geben Sie der Schaltfläche diese Aktion.

### Die gewählte Sprache bleibt erhalten

Wählt eine Schaltfläche eine Tonspur oder Untertitel, merkt sich die Disc das: **Jeder danach gestartete
Titel** spielt diese Spur, wenn er eine hat (mit dieser Nummer oder in dieser Sprache). Ein Titel ohne sie
spielt seine erste Tonspur und seine eigenen Untertitel **Beim Start**. So funktioniert ein Menü „Sprachen“:
Der Zuschauer wählt einmal, und die ganze Disc folgt.

> [!NOTE]
> Mit **Spurnummer** merkt sich die Disc eine **Nummer**, keine Sprache. Ist „Spur 2“ in einem Titel Englisch
> und in einem anderen ein Kommentar, bekommt der Zuschauer dort den Kommentar. Geben Sie den Spuren aller
> Titel dieselbe Reihenfolge, oder [wählen Sie nach Sprache](#nach-sprache-auswählen).

### Nach Sprache auswählen

Neu in 2.11.0. Bei einer Schaltfläche eines Disc-Menüs haben **Tonspur wählen** und **Untertitel wählen** die
Einstellung **Auswahl nach**:

* **Spurnummer** (die Voreinstellung): die Spur mit dieser Nummer in der Spalte **Disc**, wie oben;
* **Sprache**: Die Liste **Sprache** bietet die Sprachen der Tonspuren oder Untertitel an, die Ihre Titel auf
  die Disc bringen, jede in ihrer eigenen Sprache geschrieben („Français“, „English“, „Deutsch“; eine in
  einem anderen Alphabet geschriebene Sprache wird in der Sprache des Fensters benannt). **Auswahl nach** ist
  ausgegraut, wenn keine Spur eine bekannte Sprache hat.

Jeder Titel spielt dann seine **erste** Spur in dieser Sprache, wo auch immer sie in der Liste steht: Hat ein
Titel mehrere, etwa eine Tonfassung und einen Kommentar, prüfen Sie ihre Reihenfolge. Ein Titel ohne Spur in
dieser Sprache spielt seine erste Tonspur oder behält seine eigenen Untertitel **Beim Start**. Die Prüfungen
des Fensters **Disc kompilieren** nennen solche Titel (außer Diashows und Titeln ganz ohne Ton oder ohne
Untertitel) und die Titel mit mehreren Spuren dieser Sprache. Ist die erste von mehreren Untertitelspuren eine
erzwungene und folgt eine vollständige, raten sie, die vollständige mit den Pfeilen im Abschnitt
**Untertitel** der Registerkarte **Titel** über sie zu schieben. Die Wahl gilt, bis eine andere Schaltfläche
eine Nummer, **Aus** oder eine andere Sprache wählt. **Noch auf keinem Player ausprobiert.**

### Die Fortsetzen-Schaltfläche (experimentell)

Neu in 2.11.0, **experimentell: noch nie auf einem Player ausprobiert**. **Wiedergabe fortsetzen** bringt den
Zuschauer zu dem Video zurück, das er verlassen hat, um in die Menüs zu gehen: Legen Sie die Aktion zum
Beispiel auf eine Schaltfläche des Hauptmenüs.

* Ein Video gilt als „verlassen“, wenn der Zuschauer während seiner Wiedergabe **Top Menu** drückt oder eine
  Schaltfläche seines Pop-up-Menüs, die zu einem Menü führt. Das Blättern durch die Menüs oder ein erneutes
  **Top Menu** ändert daran nichts.
* Die Schaltfläche setzt das Video dort fort, wo es war (ein Player beginnt vielleicht wieder bei einem nahen
  Bild), mit dem Ton und den Untertiteln, die es hatte. Gehörte es zu einer Titelreihe, geht die Reihe weiter.
* Nur das zuletzt verlassene Video wird gemerkt: Ein anderes zu starten ersetzt es. Gibt es kein Video zum
  Fortsetzen (wenn die Disc gerade gestartet ist oder nach dem Ende des Videos), tut die Schaltfläche nichts.
* Eine Tonspur oder Untertitel, die der Zuschauer inzwischen in den Menüs wählt, gelten für die danach
  gestarteten Videos: Das fortgesetzte Video behält seine eigenen.
* Nur die Schaltflächen der Disc-Menüs haben diese Aktion, nicht die eines Pop-up-Menüs. Machen Sie sie nicht
  zur Standardschaltfläche des ersten Menüs, denn beim Start der Disc gibt es nichts fortzusetzen.

### Im Pop-up-Menü eines Titels

Die Schaltflächen eines [Pop-up-Menüs](05-videos-and-titles.md#pop-up-menü) haben dieselben Aktionen, mit
einigen Unterschieden:

* **Jede Schaltfläche schließt das Menü.** Eine Schaltfläche ohne Aktion tut nur das: Wo die anderen Menüs
  **Keine Aktion** sagen, steht hier **Menü schließen**.
* **Tonspur wählen** und **Untertitel wählen** wirken sofort auf den Film, der weiterläuft. Die Spuren sind
  die des Titels, in einer Liste mit ihren Nummern und ihren Sprachen (eine Auswahl nach Sprache gibt es hier
  nicht). Die Wahl bleibt für die danach gestarteten Titel erhalten, wie oben. Hat der Titel diese Spur nicht
  mehr, lässt die Schaltfläche den Ton oder die Untertitel, wie sie sind, und die Prüfungen sagen es.
* **Ab einem Kapitel abspielen** geht bei demselben Titel dorthin, ohne den Film neu zu starten. Auch die
  Kapitel stehen in einer Liste, mit ihren Namen und ihren Zeitpunkten. **Titel abspielen** bei demselben
  Titel kehrt an seinen Anfang zurück, ebenfalls ohne den Film zu verlassen (**Von Anfang an** im fertigen
  Menü).
* **Zu einem Menü wechseln** sowie **Titel abspielen** oder **Ab einem Kapitel abspielen** bei einem anderen
  Titel verlassen den Film, wie es die Schaltflächen eines jeden Menüs tun. **Titel nacheinander abspielen**
  beginnt seine Reihe beim ersten Titel.
* **Wiedergabe fortsetzen** wird nicht angeboten: Unter dem Menü läuft der Film noch.
* **Kein Bild eines Videos.** Eine [Video-Miniatur](#video-miniaturen) wird in den Hintergrund eines Menüs
  gebrannt, und ein Pop-up-Menü hat keinen Hintergrund: Seine Schaltflächen haben keinen Abschnitt
  **Video-Miniatur**. Eine Schaltfläche, die schon eine Miniatur hat (etwa aus einem anderen Menü kopiert),
  zeigt das Wiedergabesymbol, auch auf der Disc, und die Prüfungen sagen es; wählen Sie unter **Quelltitel**
  den Eintrag **(keine — nur Text)**, um sie zu entfernen. Ein [Bild](#bilder-auf-einer-schaltfläche) und eine
  [Form](#die-form-einer-schaltfläche) wirken wie auf jeder Schaltfläche.

## Zwischen Schaltflächen wechseln: die Navigation

Auf einem Player springen die Pfeiltasten der Fernbedienung von einer Schaltfläche zur nächsten. Für jede
Schaltfläche und jede Pfeiltaste speichert BDStyler die Schaltfläche, zu der sie führt.

* **Navigation des Menüs berechnen**, auf der Registerkarte **Navigation** einer Schaltfläche (oder des
  Menüs, wenn nichts ausgewählt ist), berechnet sie alle aus der Lage der Schaltflächen: ↓ führt zur
  nächsten Schaltfläche darunter, und so weiter. Führen Sie sie erneut aus, nachdem Sie Schaltflächen
  verschoben haben. In einem Raster von Schaltflächen, etwa einer Kapitelseite, führen ← und → auch vom
  Ende einer Zeile zum Anfang der nächsten und von der letzten Schaltfläche zurück zur ersten; ← vom
  ersten Kapitel einer Seite führt zu **Vorherige**, → vom letzten zu **Nächste**.
* Um eine von Hand zu ändern, hat die Registerkarte **Navigation** einer Schaltfläche eine Liste je
  Richtung (**Oben**, **Unten**, **Links**, **Rechts**); **(keine)** bedeutet, dass diese Pfeiltaste nichts
  tut.
* **Beim Öffnen des Menüs ausgewählt** macht diese Schaltfläche zu der, die beim Erscheinen des Menüs
  hervorgehoben ist (die **Standardschaltfläche** des Menüs).

**Ansicht › Navigationslinks** zeichnet Pfeile zwischen den Schaltflächen, und **Ansicht ›
Schaltflächennummern** nummeriert sie, damit Sie die Wege auf einen Blick prüfen können. Eine Schaltfläche,
die für ihre Nummer zu klein angezeigt wird, hat keine: Vergrößern Sie dann die Ansicht. Die beste Probe ist
die [Simulation](08-trying-the-disc.md): Gehen Sie mit den Pfeiltasten überallhin.

Die Prüfungen im Fenster **Disc kompilieren** warnen Sie vor einer Schaltfläche, die keine Pfeiltaste
erreicht.

## Video-Miniaturen

*Experimentell, seit 2.2.0: Das Bild wird in das Menü gebrannt, und **noch kein Player hat es gezeigt**.*

Der Abschnitt **Video-Miniatur** der Registerkarte **Eigenschaften** reserviert den oberen Teil einer
Schaltfläche für ein Bild aus einem Video: Wählen Sie einen **Quelltitel** und einen **Zeitpunkt**. Die
Schaltfläche zeigt dann dieses Bild dort, wo das Wiedergabesymbol war, sobald BDStyler es dem Video
entnommen hat (einen Moment, im Hintergrund; solange zeigt sich das Symbol), im Menü, das Sie bearbeiten,
und in den Bildern der Menüs im Seitenbereich. Eine Schaltfläche, die kein Video zeigt, wird wie zuvor
gezeichnet.

* **Wo es sitzt.** Das Bild nimmt die oberen 62 % dessen, was innerhalb der Schaltfläche liegt, und die
  Beschriftung bleibt darunter (außer wenn der [Text getrennt vom Bild](#text-getrennt-vom-bild) steht). Es
  **füllt** seinen Bereich, und was überragt, wird abgeschnitten: Eine breite, niedrige Schaltfläche zeigt
  also einen Streifen des Videos; machen Sie die Schaltfläche höher, um mehr davon zu sehen. Es folgt dem
  Umriss der Schaltfläche (ihren runden Ecken, bei einem Rechteck).
* **Die Beschriftung** hat, was unter dem Bild übrig bleibt. Ist eine Zeile ihrer Buchstaben höher als das,
  werden sie kleiner gezeichnet, so groß, wie dieser Platz es zulässt, damit eine einzeilige Beschriftung nicht
  abgeschnitten wird: Die 40-Pixel-Buchstaben einer neuen Schaltfläche, die 90 Pixel hoch ist, werden mit 22
  gezeichnet. Die **Größe** der Schaltfläche bleibt, wie Sie sie eingestellt haben; die Buchstaben werden wieder
  in dieser Größe gezeichnet, wenn die Schaltfläche hoch genug ist oder kein Video zeigt. Ist unter dem Bild für
  weniger als etwa anderthalb Zeilen der Buchstaben Platz, wie in einer neuen Schaltfläche, so wird von einer
  Beschriftung, die für eine Zeile zu lang ist, nur die erste Zeile gezeigt: Kürzen Sie sie, oder machen Sie die
  Schaltfläche breiter. Eine Schaltfläche in einer anderen [Form](#die-form-einer-schaltfläche) hat die
  Buchstaben eines Rechtecks ihrer Größe, und ihr Bild macht ihnen Platz.
* **Der Zeitpunkt** ist der eines **Bildes des Videos**, wie bei einem Kapitel: 20 Sekunden in einem Video
  mit 23,976 Bildern pro Sekunde sind das Bild, das bei 20,020 s erscheint. Nach dem Ende des Videos wird
  das letzte Bild genommen (die Prüfungen sagen es).
* **Auf den Karten der Vorlagen** wird das Bild gewählt, wenn ihr Titel sein Video bekommt (bei einem
  Zehntel der Dauer oder eine Sekunde nach dem Beginn ihres Kapitels), und es folgt ihrem Kapitel, wenn
  Sie es verschieben, oder es zeigt, wenn Sie der Karte ein anderes Kapitel oder Video geben, das Bild
  davon, außer Sie haben das Bild selbst gewählt.
* **Auf dem Bild wählen…** unter dem Zeitpunkt öffnet das Bild des Quelltitels. Bewegen Sie sich darin wie
  bei den [Kapiteln](05-videos-and-titles.md#kapitel-im-bild-setzen) (Schieberegler, Tasten, **‹** und
  **›**), oder geben Sie einen Zeitpunkt ein, und klicken Sie dann auf **Dieses Bild wählen**. Die Wahl
  ist ein Schritt für **Strg+Z**. Die Schaltfläche ist abgedunkelt, mit dem Grund in ihrem Tooltip, bis
  die Schaltfläche einen Quelltitel hat, dessen Video analysiert wurde.
* **Wann es dem Video entnommen wird.** Für den Editor, sobald das Menü gezeigt wird oder sich die
  Schaltfläche ändert (wenn Sie die Größe einer Schaltfläche ändern, wartet BDStyler einen Moment, nachdem
  Sie losgelassen haben). Für die Disc, wenn Sie auf **Kompilieren** klicken
  ([Die Disc erstellen](09-making-the-disc.md#kompilieren)), bevor die Menüs gezeichnet werden.
* **Wenn es kein Bild gibt.** Ein Video, das fehlt, noch nicht analysiert wurde oder das ffmpeg nicht lesen
  kann, oder eine Schaltfläche, die zu klein für ein Bild ist, behält das **Wiedergabesymbol**, im Editor
  und auf der Disc, und die Prüfungen und das Protokoll sagen, warum. Ein Titel, der ein leerer
  Platzhalter ist, hat ebenfalls kein Bild.
* **Auf der Disc** ist das Bild Teil des **Hintergrunds** des Menüs, und der Bereich der Schaltfläche wird
  aus den drei Bildern der Schaltfläche herausgeschnitten, damit der Hintergrund durchscheint: Das Bild
  wird mit dem Menü **komprimiert**, und seine **Farben weichen leicht ab**, stärker bei einem Video ohne
  Farbangaben. Über einem [Video hinter dem Menü](06-menus.md#ein-video-hinter-einem-menü) ist es ein
  Standbild über dem bewegten Video. Die **Android**-Anwendung zeigt das Symbol in ihrem Editor und entnimmt
  die Bilder beim Kompilieren dem Video.
  [Die Grenzen](../../advanced-guide/10-compatibility-and-limits.md) stehen im Handbuch für Fortgeschrittene
  (auf Englisch).

Ein eigenes Standbild ist weiterhin möglich: Fügen Sie es als **Bild** unter der Schaltfläche ein.

### Text getrennt vom Bild

Seit 2.8.0 kann der Name einer Schaltfläche, die ein Video zeigt, **getrennt vom Bild** auf einem eigenen Feld
stehen, und das Bild nimmt die ganze Schaltfläche ein. Haken Sie im Abschnitt **Video-Miniatur** der
Registerkarte **Eigenschaften** das Kästchen **Text getrennt vom Bild** an (es erscheint nur bei einer
Schaltfläche, die ein Video zeigt), und wählen Sie dann, wohin das Feld kommt: **Darunter**, **Rechts**,
**Links** oder **Darüber**. Ist in der Schaltfläche genug Platz, findet das Feld ihn dort; sonst kommt es
neben das Bild, außerhalb der Schaltfläche.

* **Den Text allein verschieben oder in der Größe ändern.** Klicken Sie auf die Schaltfläche, dann auf das
  Feld mit dem Text: Rahmen und Griffe liegen jetzt um den Text. Ziehen Sie ihn, ziehen Sie an einem Griff
  oder verwenden Sie die Pfeiltasten. **Esc** führt zurück zur Schaltfläche, und **Entf** entfernt den Text
  nicht für sich allein. Unter **Textbereich** geben **X**, **Y**, **↔** und **↕** seine Position und Größe an.
  Solange der Text nicht ausgewählt ist, bewegt ein Ziehen am Feld die ganze Schaltfläche.
* **Mehrere Schaltflächen.** Wählen Sie sie aus: Unter **Text der Video-Schaltflächen** gelten die vier Plätze
  und **In der Schaltfläche** für alle.
* **Zurück in die Schaltfläche.** Entfernen Sie das Häkchen (bei mehreren Schaltflächen klicken Sie auf **In der
  Schaltfläche**): Die Schaltfläche bekommt den Kasten zurück, den sie hatte, bevor Sie den Text platziert
  haben, sofern Sie seitdem weder ihre Größe geändert noch ihren Text verschoben oder das Projekt neu
  geöffnet haben. Sonst nimmt sie den Bereich ein, den Bild und Text bedecken; haben Sie den Text weit vom
  Bild weggeschoben, behält das Bild seinen Kasten.
* **Das Aussehen.** Das Feld hat den **Hintergrund**, den **Rahmen** und die abgerundeten Ecken jedes der drei
  Zustände, aber weder deren Bild noch die Form der Schaltfläche; seine Ecken sind nie stärker als 16 Pixel
  abgerundet, sonst liefe der Text darüber hinaus. Der Text steht zentriert, wenn nötig auf mehreren Zeilen; die
  Buchstaben werden kleiner, damit er passt, aber nur bis zu einer kleinen Größe; reicht das nicht, wird er
  abgeschnitten. Eine Schaltfläche mit leerer Beschriftung hat kein Feld.
* **Auf der Disc** umfasst der Bereich der Schaltfläche **beides**, ihr Bild und ihren Text. Überlappt dieser
  Bereich eine andere Schaltfläche, erstellt BDStyler die Disc nicht: Rücken Sie sie auseinander.

**Kapitelmenü erzeugen…** kann seine Schaltflächen auf diese Weise anlegen: Mit Bildern des Videos auf den
Schaltflächen wählen Sie in seiner Liste **Text der Schaltflächen** zwischen **Darunter**, **Rechts**, **Links** und
**Darüber** ([Kapitel](05-videos-and-titles.md#kapitel)).

## Ausgeblendete Schaltflächen

Eine Schaltfläche, deren Kästchen **Sichtbar** nicht angehakt ist, wird weder gezeigt noch gebrannt. Die
Pfeiltasten der anderen Schaltflächen, die zu ihr führten, tun dann nichts mehr: Klicken Sie erneut auf
**Navigation des Menüs berechnen**. Die Prüfungen listen jede ausgeblendete Schaltfläche auf, falls eine
versehentlich ausgeblendet wurde.

Weiter: [Die Disc am Bildschirm ausprobieren](08-trying-the-disc.md).
