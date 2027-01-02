# 6. Menüs

Ein Menü ist ein Bildschirm der Disc: ein Hintergrund und darauf Texte, Bilder, Formen und
Schaltflächen. Sie gestalten es wie eine Folie: klicken, ziehen, tippen. Dieses Kapitel behandelt alles
außer den Schaltflächen, die [ein eigenes Kapitel](07-buttons.md) haben.

## Menüs verwalten

* **Neues Menü** in der Werkzeugleiste (oder die Schaltfläche **+** und die Karte **Neues Menü** bei den
  Menüs, im linken Bereich) fügt ein leeres Menü hinzu.
* Mit einem Rechtsklick auf ein Menü im linken Bereich können Sie es **Öffnen**, **Umbenennen…** oder
  **Löschen** (**F2** und **Entf** benennen das ausgewählte um oder löschen es).
* **Duplizieren** (seit 2.3.0), im selben Rechtsklickmenü (oder **Strg+D** direkt nach einem Klick auf das Menü
  im linken Bereich), legt gleich dahinter eine Kopie des Menüs an, mit einer Nummer hinter dem Namen (**Kapitel
  (2)**). Die Kopie hat alles, was das Menü hat: Hintergrund, Musik, Hilfslinien, Elemente und Gruppen,
  Schaltflächen, ihre Navigation und die Standardschaltfläche. Eine Schaltfläche, die zum eigenen Menü führt,
  führt zur Kopie; die anderen Verknüpfungen bleiben, und nichts führt zur Kopie, solange Sie sie nicht für eine
  Schaltfläche oder für das [Ende eines Titels](05-videos-and-titles.md#wiedergabe) wählen. Das Hauptmenü bleibt
  dasselbe, und **Strg+Z** nimmt die Kopie wieder weg. Die [Befehlssuche](04-the-window.md#die-titelleiste)
  findet den Befehl als **Menü duplizieren**. Die Kopie einer Seite eines Kapitelmenüs ist ein gewöhnliches
  Menü: **Kapitelmenü aktualisieren** lässt sie unverändert.
* **Als Hauptmenü festlegen**, im selben Rechtsklickmenü, macht es zum **Hauptmenü**: dem Menü, das die
  Disc beim Start zeigt (außer ein Titel startet die Disc: [Videos und
  Titel](05-videos-and-titles.md#wiedergabe)), das die Taste **Top Menu** der Fernbedienung zurückholt und
  zu dem „Zurück zum Hauptmenü“ führt. Das Hauptmenü hat im linken Bereich einen ★. Eine Disc hat immer
  eines: das erste Menü, außer Sie wählen ein anderes.
* **Die Reihenfolge der Menüs ändern** (seit 2.3.0): Ziehen Sie das Bild eines Menüs im linken Bereich an eine
  andere Stelle, oder wählen Sie in seinem Rechtsklickmenü **Nach oben** und **Nach unten** (in der
  [Befehlssuche](04-the-window.md#die-titelleiste): **Menü nach oben** und **Menü nach unten**). Direkt nach
  einem Klick auf ein Menü im linken Bereich rücken Sie es mit **Strg+↑** oder **Strg+←** um eine Stelle zum
  Anfang, mit **Strg+↓** oder **Strg+→** um eine Stelle zum Ende. Sonst ändert sich nichts: Das Hauptmenü bleibt
  dasselbe, jede Schaltfläche führt wie bisher zum selben Ziel, und **Strg+Z** stellt die alte Reihenfolge
  wieder her. Auf der Disc kommt das Hauptmenü zuerst, dann die anderen in dieser Reihenfolge.

Eine Disc kann beliebig viele Menüs haben: eines für die Kapitel, eines für die Sprachen, eines für die
Extras … Schaltflächen führen von einem zum anderen.

Das Menü, das die **Pop-up**-Taste der Fernbedienung über einem Film öffnet, ist keines davon: Es gehört zu
seinem Titel ([weiter unten](#das-pop-up-menü-eines-titels)).

**Die Seiten eines Kapitelmenüs.** Wenn ein Titel viele Kapitel hat, erstellt **Kapitelmenü erzeugen…** (unter
den Kapiteln auf der Registerkarte **Titel**, [Videos und Titel](05-videos-and-titles.md#kapitel)) die Seiten
für Sie, seit 2.2.0: Jede ist ein eigenes Menü mit dem Namen „Seite 1 — *Titel*“, „Seite 2 — *Titel*“ … (die
Nummer steht vorn, damit der linke Bereich, der einen langen Namen an seinem Ende abschneidet, die Seiten
trotzdem unterscheidet), mit einer Schaltfläche für jedes Kapitel und darunter
**Vorherige**, **Zurück** und **Nächste** (kein **Zurück**, wenn die Seiten das Menü der Disc sind). Es sind
Menüs wie die anderen, und Sie können sie öffnen und nach Belieben ändern. Was man über sie wissen sollte (noch
auf keinem Player ausprobiert):

* Sie werden nach Ihrem letzten Menü hinzugefügt, im Aussehen des Hauptmenüs: sein Hintergrund, seine
  Schaltflächen und seine Schrift werden kopiert. **Die Musik eines Menüs wird nicht kopiert**, denn jede
  Seite ist ein eigener Clip. Ein [Video hinter dem Hauptmenü](#ein-video-hinter-einem-menü) wird kopiert,
  und jede Seite hat dann einen eigenen Clip mit diesem Video, der Platz auf der Disc belegt (das Fenster
  **Kapitelmenü erzeugen** sagt, wie viel).
* **Mit Zurück führt nichts zur ersten Seite**: Setzen Sie in dem Menü, in dem Sie sie haben möchten, eine
  Schaltfläche mit der Aktion **Zu einem Menü wechseln** dorthin ([Schaltflächen](07-buttons.md)). Bei Seiten, die
  das Menü der Disc sind, ist nichts zu platzieren: Die erste ist das Hauptmenü
  ([Videos und Titel](05-videos-and-titles.md#kapitel)).
* Wenn sich die Kapitel ändern, bringt **Kapitelmenü aktualisieren** die Schaltflächen, die BDStyler erstellt hat, auf
  den neuen Stand, fügt am Ende Seiten hinzu oder nimmt sie weg und lässt Ihre Änderungen in Ruhe: Dekorationen, Texte,
  Hintergründe, die Schaltflächen, die Sie erstellt haben, und das Menü, zu dem **Zurück** führt. Eine Schaltfläche,
  die ein Kapitel des Titels abspielt oder zur Seite davor oder danach führt, gilt als von BDStyler erstellt, auch wenn
  Sie sie selbst erstellt haben, und eine, deren Beschriftung Sie geändert haben, bekommt wieder den Namen ihres
  Kapitels. Jede Schaltfläche behält, wo ihr Name steht (in der Schaltfläche oder auf einem eigenen Feld unter, rechts
  neben, links neben oder über dem Bild), und eine neue Schaltfläche übernimmt das von der ersten Kapitelschaltfläche.
  Die Zahl der Spalten und Zeilen lässt sich beim Aktualisieren nicht ändern: Löschen Sie die Seiten und erzeugen Sie
  sie neu.
* Wenn Sie eine Seite von Hand löschen, erstellt **Kapitelmenü aktualisieren** sie neu, und die
  Schaltflächen, die zu ihr führten, werden auf die Seiten gerichtet, die bleiben. Eine Schaltfläche von
  Ihnen, die zu einer Seite führte, die eine Aktualisierung wegnimmt, zeigt danach auf nichts: Richten Sie
  sie auf eine andere Seite.
* Wenn Sie den Titel löschen, bleiben seine Seiten, mit Schaltflächen, die ins Leere führen: Löschen Sie sie
  wie jedes Menü. Seiten, die das Menü der Disc sind, verschwinden dagegen mit ihrem Titel, und die Seiten davor
  und danach werden verbunden (eine Seite, auf die Sie eine Schaltfläche gesetzt haben, die woandershin führt,
  bleibt). Eine Vorlage, die Sie aus einem Projekt machen, behält ihre Seiten: Sobald in jedem Platz ein Video
  ist, bringen Sie sie mit **Kapitelmenü aktualisieren** auf den neuen Stand.
* Bilder des Videos auf den Schaltflächen sind ein Experiment (das Fenster **Kapitelmenü erzeugen** hat ein Kästchen
  dafür). Mit ihnen legt seine Liste **Text der Schaltflächen** (seit 2.10.0) fest, wo der Name jedes Kapitels steht: zum Einstieg
  **In der Schaltfläche**, unter dem Bild, oder **Darunter**, **Rechts**, **Links** oder **Darüber** auf einem eigenen
  Feld ([Text getrennt vom Bild](07-buttons.md#text-getrennt-vom-bild)). Bild und Feld füllen den Platz der
  Schaltfläche: Steht der Name rechts oder links, ist das Bild kleiner und behält seine Proportionen, und der Name
  läuft bei Bedarf über mehrere Zeilen; steht er darunter oder darüber, behält das Bild die Breite der Schaltfläche und
  zeigt einen breiten Streifen des Videos, wie in der Schaltfläche. Lässt ein dichtes Raster oder ein breiter Rahmen
  der Schaltflächen dafür keinen Platz (das Bild wäre nur noch ein schmaler Strich oder das Feld zu schmal), bleiben die
  Namen in den Schaltflächen, und das Fenster sagt es. Sind Namen lang, wird die Schrift der Kapitelnamen auf allen
  Seiten gleich kleiner, damit sie auf die Felder passen (darunter und darüber bei Ihren eigenen Namen höchstens um ein Fünftel); ein sehr
  langer Name, oder ein langer bei 4 oder 5 Spalten, kann trotzdem mit „…“ gekürzt werden, auf einem Feld manchmal
  kürzer als in der Schaltfläche. Eine spätere Aktualisierung des Menüs behält diese Größe. Eine Schaltfläche einer
  Seite ist für die **Farbpalette** wie jede andere und ändert ihre Farben mit denen der anderen Menüs.

## Die Eigenschaften eines Menüs

Klicken Sie auf einen leeren Teil des Menüs (oder drücken Sie **Esc**): Die Registerkarte
**Eigenschaften** des rechten Bereichs zeigt das Menü selbst, in Abschnitten: **Menü**, **Hintergrund**,
**Musik** und **Informationen**.

* **Name**: der Name des Menüs in BDStyler. Der Zuschauer sieht ihn nicht.
* **Auflösung**: die Größe des Menüs, die **die Größe der Disc** ist: 1920 × 1080 bei einer normalen Disc,
  1280 × 720 bei einer **720p-Disc** (einem experimentellen Format, nur teilweise auf einem Player mit 50 Bildern pro Sekunde
  abgespielt: siehe [Die Disc erstellen](09-making-the-disc.md)). Sie wird angezeigt, nicht gewählt. Ein Menü in
  der anderen Größe (ein Projekt für eine andere Disc oder aus einer alten BDStyler-Version) sagt das in
  Rot unter der Größe und lässt sich nicht brennen, bis es umgewandelt ist: Klicken Sie auf **In das
  Disc-Format umwandeln**. Das Menü nimmt die Größe der Disc an, und seine Elemente, ihre Texte, ihre
  Ränder, die Konturen und Schatten ihrer Effekte und Ihre Hilfslinien werden im selben Verhältnis
  verschoben und in der Größe geändert, in einem Schritt für **Strg+Z**. Ein Menü in 1280 × 720, das in
  1920 × 1080 umgewandelt und zurückgewandelt wird, kann hier und da um ein Pixel abweichen; **Strg+Z**
  ist der genaue Weg zurück. Wenn Sie das Videoformat der Disc ändern, werden alle ihre Menüs auf einmal
  umgewandelt.
* **Standardschaltfläche**: die Schaltfläche, die hervorgehoben ist, wenn das Menü erscheint; **(erste
  Schaltfläche)** bedeutet die erste Schaltfläche des Menüs.
* **Am Ende seiner Dauer** (seit 2.13.0, experimentell): was der Player tut, wenn das Menü so lange angezeigt
  wurde, wie es dauert ([Was nach einem Menü geschieht](#was-nach-einem-menü-geschieht)).
* **Menüdauer** (seit 2.8.0), nur bei einem Menü mit Musik, mit einem Video dahinter oder mit etwas, das an
  seinem Ende geschehen soll: wie lange sein Clip auf der Disc dauert oder wie lange das Menü stehen bleibt
  ([Die Dauer eines Menüs](#die-dauer-eines-menüs)).
* **Hintergrund** und **Musik**: siehe unten.
* **Informationen**: wie viele Elemente und Schaltflächen das Menü enthält, die Vorlage des Projekts und die
  [Blu-ray-Prüfung](04-the-window.md#der-bereich-eigenschaften).

## Der Hintergrund

Der Hintergrund steht im Abschnitt **Hintergrund** der Eigenschaften des Menüs (oder klicken Sie auf die
Zeile **Hintergrund** am Ende der [Ebenenliste](#ebenen)), wo **Typ** anbietet:

* **Einfarbig**: eine Farbe für das ganze Menü.
* **Standbild**: ein Bild (PNG, JPEG, BMP, GIF, WebP oder TIFF), mit einer **Skalierung**:
  * **Füllen (beschneiden)**: Das Bild füllt das Menü; was über das Format 16:9 hinausgeht, wird
    abgeschnitten.
  * **Einpassen**: Das ganze Bild wird gezeigt, mit der Hintergrundfarbe drumherum, wenn sein Format
    nicht 16:9 ist.
  * **Strecken**: Das Bild wird auf das Menü gestreckt, notfalls verzerrt.
* **Video in Schleife** (seit 2.8.0): Hinter dem Menü läuft ein Video, immer wieder. Auch dafür gibt es
  eine **Skalierung**. Siehe [Ein Video hinter einem Menü](#ein-video-hinter-einem-menü).

Bestes Ergebnis: ein Bild mit 1920 × 1080 Pixeln oder größer im Format 16:9.

### Ein Video hinter einem Menü

Wählen Sie **Video in Schleife** als **Typ** und dann die Datei mit der Schaltfläche **…** in der Zeile
**Video** (MKV, MP4, MOV, AVI, M2TS, MTS, TS, M4V, WMV; andere Dateien über „Alle Dateien“). Die
Schaltflächen, Texte und Bilder des Menüs bleiben über dem Video. **Skalierung** passt das Video an das Menü
an, wie ein Bild: **Füllen (beschneiden)**, **Einpassen** (die Hintergrundfarbe ist drumherum zu sehen) oder
**Strecken**. Eine Datei, die BDStyler nicht lesen kann oder die kein Video enthält, wird abgelehnt, und das
Menü bleibt, wie es war.

> [!WARNING]
> **Ein Video hinter einem Menü ist experimentell: Es wurde noch nie auf einem Player ausprobiert.**
> Probieren Sie es zuerst auf einer wiederbeschreibbaren Disc aus.

* **Der Ton des Videos ist nicht zu hören.** Ein Menü spielt nur seine [Musik](#musik); ohne Musik ist es
  stumm.
* Das Video läuft **in einer Schleife**, solange das Menü angezeigt wird. Es wird wiederholt, um die
  [Dauer des Menüs](#die-dauer-eines-menüs) zu füllen, und abgeschnitten, wenn es länger ist.
* Der Editor, die Bilder der Menüs im linken Bereich und die [Simulation](08-trying-the-disc.md) zeigen nur
  das **erste Bild** des Videos.
* Beim Erstellen der Disc bekommt jedes Menü mit einem Video einen eigenen Clip, der aus dem Video gemacht
  wird. Das dauert bei jedem Menü ein paar Minuten, und der Clip belegt **Platz auf der Disc**: höchstens
  etwa 450 MB bei einem Clip von fünf Minuten auf einer Blu-ray-Disc. Unter den Feldern sagt BDStyler, wie
  lange der Clip dieses Menüs dauert und wie viel er höchstens belegt. Eine kürzere **Menüdauer** ergibt
  einen viel kleineren Clip.
* Wird die Datei verschoben, umbenannt oder gelöscht, erstellt BDStyler die Disc erst, wenn Sie sie erneut
  auswählen. Solange kein Video gewählt ist, wird die Hintergrundfarbe verwendet.
* Ein mit einer älteren Version erstelltes Projekt, das schon ein Video in Schleife hatte, bringt es jetzt
  auf die Disc.
* Ein Pop-up-Menü hat keinen Hintergrund: Es hat kein Video.

## Musik

Ein Menü kann Musik spielen, solange es angezeigt wird. Im Abschnitt **Musik** der Eigenschaften des
Menüs wählt **Auswählen…** eine Tondatei (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA);
**Entfernen** nimmt sie wieder weg; ein Menü ohne Musik ist stumm.

Die Musik läuft in einer Schleife, solange das Menü angezeigt wird. Eine kurze Musik wird aneinandergereiht
wiederholt, damit sie mindestens fünf Minuten dauert, außer Sie wählen eine
[Dauer für das Menü](#die-dauer-eines-menüs).

Seit 2.8.0 lassen **Einblendung** und **Ausblendung**, die erscheinen, sobald eine Musik gewählt ist, die
Musik zu Beginn des Menüs anschwellen und an seinem Ende leiser werden, über 0 bis 60 Sekunden (bei 0 gibt
es keine). Beide gelten **einmal für den ganzen Clip**, nicht bei jeder Wiederholung der Musik: Die
Ausblendung kommt, kurz bevor der Player das Menü neu startet. Eine Ein- oder Ausblendung, die länger als der
Clip ist, wird gekürzt. Wenn Sie die Musik wechseln, bleiben Ein- und Ausblendung erhalten.

> [!WARNING]
> **Menümusik ist experimentell.** Zwei Player haben sie abgespielt. Auf dem ersten wurde der Bildschirm
> bei jedem Neustart der Musik ein paar Sekunden schwarz, und die Hervorhebung sprang zur ersten
> Schaltfläche zurück. Version 1.0 hat geändert, wie die Disc damit umgeht: Auf dem zweiten, mit einer
> Disc der Version 1.0, trat weder das eine noch das andere auf; der erste wurde seitdem nicht noch einmal
> ausprobiert. Probieren Sie sie zuerst auf einer wiederbeschreibbaren Disc aus.

## Die Dauer eines Menüs

Ein Menü mit Musik oder mit einem Video dahinter ist ein kurzer Film, den der Player neu startet, wenn er zu
Ende ist. Dabei kann kurz ein Schwarzbild zu sehen sein. Seit 2.8.0 legt **Menüdauer** im Abschnitt **Menü**
fest, wie lang dieser Film ist:

* **Automatisch (≥ 5 min)**, die Vorgabe: mindestens fünf Minuten, damit das Menü selten von vorn beginnt.
  Die Musik wird ganz gespielt, so oft wie nötig; hat das Menü auch ein Video, dauert es mindestens so lange
  wie das Video (bis zu 10 Minuten). Bei einem Video ohne Musik wird das Video ganz abgespielt, so oft wie
  nötig; ein Video, das länger als 10 Minuten ist, wird dort abgeschnitten.
* Eine eigene Dauer, von 5 Sekunden bis zu 1 Stunde: Musik und Video werden wiederholt oder abgeschnitten,
  um diese Zeit genau zu füllen.

Eine kurze Dauer macht die Disc kleiner und schneller fertig, aber das Menü beginnt öfter von vorn. Ein Menü
ohne Musik und ohne Video ist kein solcher Film: Bei ihm gibt es dieses Feld erst, wenn für
[sein Ende](#was-nach-einem-menü-geschieht) etwas gewählt ist. Ein Pop-up-Menü hat es nie.

## Was nach einem Menü geschieht

Seit 2.13.0 legt **Am Ende seiner Dauer** im Abschnitt **Menü** der Eigenschaften eines Menüs fest, was der
Player tut, wenn das Menü so lange angezeigt wurde, wie es dauert:

* **Das Menü beginnt von vorn** (ein Menü mit Musik oder Video) oder **Das Menü bleibt stehen** (ein
  unbewegtes Menü): die Vorgabe, so wie eine Disc es bisher tat;
* **Wiedergabe beenden**: Es wird nichts mehr abgespielt;
* **„…“ abspielen**: ein Titel der Disc, etwa der Film, der dann von selbst startet, wenn niemand wählt;
* **Zurück zum Hauptmenü** oder **Menü „…“**: ein anderes Menü.

**Menüdauer** sagt dann, nach welcher Zeit. Ein unbewegtes Menü zeigt dieses Feld, sobald ein Ende gewählt ist:
zunächst 60 Sekunden, von 5 Sekunden bis zu 1 Stunde. Ein Menü mit Musik oder Video behält seine Dauer; bei
**Automatisch (≥ 5 min)** kommt das Ende erst nach mindestens fünf Minuten.

> [!WARNING]
> **Experimentell: nie an einem Player erprobt.** Probieren Sie es zuerst mit einer wiederbeschreibbaren Disc.

* Die Zeit zählt ab dem Erscheinen des Menüs. Der Wechsel von Schaltfläche zu Schaltfläche beginnt sie nicht
  neu: Wer das Menü noch liest, wird herausgeführt, wenn sie abgelaufen ist. Wird das Menü erneut angezeigt,
  beginnt sie neu.
* Damit das Ende nicht von Hand erreicht wird, bittet die Disc den Player, nächstes Kapitel, schnellen Vorlauf
  und den Sprung zu einer Zeit abzulehnen, solange ein solches Menü angezeigt wird. Ein Player kann ein
  unbewegtes Menü dennoch vorzeitig beenden, zum Beispiel mit seiner **Wiedergabe**-Taste.
* Ein Ende, das einen Titel abspielt, spielt ihn allein, auch nach **Alle abspielen**. Eine Schaltfläche
  [**Wiedergabe fortsetzen**](07-buttons.md#die-fortsetzen-schaltfläche-experimentell) weiß dann nicht mehr, wo
  der Film stand. Ein Ende, das ein anderes Menü zeigt, behält das.
* Die [Simulation](08-trying-the-disc.md) zählt die Zeit nicht: Drücken Sie in einem Menü **Ende**, um zu sehen,
  was danach kommt.

## Elemente hinzufügen

Die Schaltflächen unter **Hinzufügen** in der Werkzeugleiste fügen hinzu:

| Element | Was es ist | Taste |
|---|---|---|
| **Text** | eine Zeile oder ein Absatz Text | **T** |
| **Bild** | eine Bilddatei: ein Logo, ein Foto, eine Zeichnung mit Transparenz (PNG) | |
| **Form** | eine farbige Form: Rechteck, Ellipse, Dreieck, Raute, Fünfeck, Sechseck, Achteck, Stern, Herz, Pfeil, Winkel, Parallelogramm, Kreuz, Banner, Sprechblase | |
| **Schaltfläche** | etwas, das der Zuschauer bestätigen kann: siehe [Schaltflächen](07-buttons.md) | **B** |

Das neue Element erscheint in der Mitte des sichtbaren Teils des Menüs, ausgewählt: Seine Eigenschaften
stehen rechts. Sie können auch ein Bild aus Ihrem Dateimanager auf das Menü ziehen: Es wird zu einem Bild
des Menüs.

## Auswählen, verschieben, Größe ändern

* **Klicken** Sie auf ein Element, um es auszuwählen. **Strg**+Klick oder **Umschalt**+Klick fügt ein
  Element der Auswahl hinzu oder entfernt es. **Strg+A** wählt alles aus, auch gesperrte Elemente; **Esc**
  hebt die Auswahl auf.
* **Ziehen Sie ein Rechteck** von einer leeren Stelle des Menüs aus auf, um alle Elemente auszuwählen, die
  es berührt; mit gedrückter **Strg**- oder **Umschalt**taste kommen sie zur Auswahl hinzu. Das Rechteck
  kann auch auf einem [gesperrten](#sichtbar-und-gesperrt) Element beginnen, etwa einem Hintergrundbild
  oder dem Rahmen mancher Vorlagen, und es erfasst keine gesperrten Elemente: **Entf** löscht sie danach also
  nicht. Die einzige Ausnahme ist ein gesperrtes Element einer [Gruppe](#gruppieren), die auch nicht
  gesperrte Elemente hat: Es kommt mit seiner Gruppe, wenn das Rechteck eines von diesen berührt, und auf
  ihm beginnt kein Rechteck.
* **Ziehen** Sie ein ausgewähltes Element, um es zu verschieben. Die **Pfeiltasten** verschieben es um
  einen Pixel, **Umschalt**+Pfeiltasten um zehn.
* **Ziehen Sie einen Griff** (die kleinen Quadrate um die Auswahl), um die Größe zu ändern. Bei mehreren
  ausgewählten Elementen siehe
  [Die Größe mehrerer Elemente auf einmal ändern](#die-größe-mehrerer-elemente-auf-einmal-ändern).
* **Entf** löscht die Auswahl.
* **Doppelklicken** Sie auf ein Element, um zu seinem Hauptfeld auf der Registerkarte **Eigenschaften** zu
  springen (dem Text eines Textes, der Beschriftung einer Schaltfläche). Bei einem Element einer
  [Gruppe](#gruppieren) holt es dieses Element außerdem aus seiner Gruppe heraus.

### Genaue Positionen

Der Abschnitt **Position** der Registerkarte **Eigenschaften** gibt die Position (**X**, **Y**: die linke
obere Ecke, in Pixeln, von der linken oberen Ecke des Menüs aus) und die Größe (**↔** Breite, **↕** Höhe)
des Elements an. Geben Sie Zahlen für ein genaues Layout ein. Das Menü misst 1920 × 1080 Pixel
(1280 × 720 bei einer 720p-Disc: Die Größe des Menüs ist die Größe der Disc). Der Abschnitt darüber, nach
der Art des Elements benannt (**Text**, **Bild**, **Form** oder **Schaltfläche**), enthält seinen
**Name**, der nur für Sie ist.

### Die Größe mehrerer Elemente auf einmal ändern

Seit 2.8.0 umgibt ein gestrichelter Rahmen mit acht Griffen die Auswahl, wenn zwei oder mehr nicht gesperrte
Elemente (oder eine Gruppe) ausgewählt sind. Ziehen Sie an einem Griff, um die Größe aller zusammen zu ändern:
Sie behalten ihre Anordnung untereinander.

* Beim Ziehen an einer **Ecke** bleiben die Proportionen erhalten, solange **Proportionen beibehalten** (unten)
  angehakt ist, wie es anfangs der Fall ist; mit gedrückter **Umschalt**taste ist es umgekehrt. Ein Griff an
  einer **Seite** streckt nur in eine Richtung.
* Die gegenüberliegende Ecke oder Seite bleibt, wo sie ist, und die Ränder
  [rasten ein](#raster-einrasten-und-sicherheitsbereiche). Ein Element, das im Menü war, bleibt darin, und
  keine Seite, die länger als 16 Pixel ist, wird kürzer als 16 Pixel.
* Eine Form, die um einen anderen Winkel als eine Vierteldrehung gedreht ist, zwingt die ganze Auswahl, ihre
  Proportionen zu behalten. Ein gesperrtes Element bleibt, wie es ist; ein ausgeblendetes Element einer
  Gruppe, deren Größe als Ganzes geändert wird, folgt seiner Gruppe.
* Eine Video-Schaltfläche, deren Text [getrennt vom Bild](07-buttons.md#text-getrennt-vom-bild) steht, wird
  mitsamt ihrem Text skaliert.
* Ein einziges **Strg+Z** nimmt die ganze Größenänderung zurück.

Sind mehrere Elemente ausgewählt, gibt **Bereich der Auswahl** auf der Registerkarte **Eigenschaften** den
Kasten an, der sie alle umschließt: **X**, **Y**, **↔** (Breite) und **↕** (Höhe). Geben Sie **X** oder **Y**
ein, um die Elemente zusammen zu verschieben, **↔** oder **↕**, um ihre Größe von der linken oberen Ecke aus
zu ändern. Zwei Kästchen legen fest, wie das geschieht, für die Felder und für die Griffe:

* **Proportionen beibehalten**, anfangs angehakt: Breite und Höhe ändern sich gemeinsam.
* **Auch die Texte skalieren**, anfangs nicht angehakt: Buchstaben, Rahmen, abgerundete Ecken, Konturen und
  Schatten werden mit skaliert, um den kleineren der beiden Faktoren. Ohne das Häkchen behalten sie ihre
  Größe.

BDStyler merkt sich die beiden Kästchen nicht, wenn Sie das Fenster schließen.

### Der Stil mehrerer Elemente auf einmal

Seit 2.10.0 stellt die Registerkarte **Stil** mehrere ausgewählte Elemente gemeinsam ein. Sie enthält die
Abschnitte jeder Art von Element in der Auswahl: **Schriftart** für Texte und Schaltflächen, **Aussehen
(3 Zustände)** für Schaltflächen, **Kontur** für Texte und Schaltflächen, **Füllung und Kontur** und
**Farbverlauf** für Formen, **Schatten** für Texte, Formen und Schaltflächen, **Deckkraft** für Bilder. Bei einer
Schaltfläche sind **Kontur** und **Schatten** die [ihrer Beschriftung](07-buttons.md#kontur-und-schatten-der-beschriftung).
Ein Abschnitt, der nur Schaltflächen betrifft, heißt **Textkontur** bzw. **Textschatten**. Betrifft etwas nur
einen Teil der Elemente, sagt eine Zeile **Gilt für:**, welche.

* Unterscheiden sich die Elemente, zeigt ein Feld **(verschieden)**, eine Farbe zeigt ihre Farben
  nebeneinander, und ein Kästchen ist halb angehakt. Nichts ändert sich, solange Sie selbst kein Feld ändern.
* Ein Wert, den Sie angeben, gilt für alle Elemente, die diese Einstellung haben, auch für gesperrte; ein
  einziges **Strg+Z** nimmt ihn zurück.
* In einem Zahlenfeld mit **(verschieden)** erhöhen oder verringern die Pfeile jedes Element von seiner eigenen
  Zahl aus; eine eingegebene Zahl gilt für alle.
* Ein Bild, das Sie für eine Schaltfläche wählen, erhalten alle ausgewählten Schaltflächen; **×** entfernt es
  bei allen.

### Sichtbar und gesperrt

* **Sichtbar**: Entfernen Sie das Häkchen, um ein Element auszublenden. Ein ausgeblendetes Element wird im
  Editor nicht gezeigt und nicht gebrannt. Praktisch, um eine Variante auszuprobieren, ohne etwas zu
  löschen. Ein ausgeblendetes Element lässt sich im Menü nicht mehr auswählen: Um es wieder zu zeigen,
  klicken Sie in der [Ebenenliste](#ebenen) auf sein Auge.
* **Gesperrt**: Ein gesperrtes Element lässt sich nicht versehentlich verschieben oder in der Größe
  ändern, etwa ein Hintergrundbild.

Das Auge und das Schloss der [Ebenenliste](#ebenen) tun dasselbe, ohne das Element auszuwählen.

## Anordnen

### Ausrichten und verteilen

**Ausrichten** in der Werkzeugleiste (oder im Rechtsklickmenü) öffnet die Liste:

* **Links ausrichten**, **Horizontal zentrieren**, **Rechts ausrichten**;
* **Oben ausrichten**, **Vertikal zentrieren**, **Unten ausrichten**;
* **Horizontal verteilen**, **Vertikal verteilen**: gleiche Abstände zwischen drei oder mehr Elementen;
  die beiden äußersten Elemente bleiben, wo sie sind.

Die Ausrichtungen gelten für die ganze Auswahl. Ein einzelnes Element richtet sich am Menü aus:
**Horizontal zentrieren** setzt es in die Mitte des Bildschirms.

### Stapelreihenfolge

Elemente liegen übereinander, das zuletzt hinzugefügte obenauf. Um das zu ändern, verwenden Sie die
Schaltflächen **Vordergrund**, **Hintergrund**, **Ebene vor** und **Ebene zurück** der Werkzeugleiste oder das
Rechtsklickmenü, das ihre vollen Namen nennt:

| Befehl | Tastenkombination |
|---|---|
| **In den Vordergrund** | **Strg+Umschalt+]** |
| **Eine Ebene nach vorne** | **Strg+]** |
| **Eine Ebene nach hinten** | **Strg+[** |
| **In den Hintergrund** | **Strg+Umschalt+[** |

Sie können auch eine Zeile der [Ebenenliste](#ebenen) an die gewünschte Stelle im Stapel ziehen.

### Gruppieren

Wählen Sie zwei oder mehr Elemente aus und drücken Sie **Strg+G** (die Schaltfläche **Gruppieren** der
Werkzeugleiste oder per Rechtsklick), um sie zu einer **Gruppe** zu machen. Die Elemente einer Gruppe
werden wie eines behandelt:

* Ein Klick auf eines von ihnen oder ein Auswahlrechteck, das ein nicht gesperrtes berührt, wählt die
  ganze Gruppe aus, gesperrte Elemente eingeschlossen; **Strg**+Klick (oder **Umschalt**+Klick) auf eines
  von ihnen fügt die ganze Gruppe der Auswahl hinzu oder nimmt sie heraus;
* Ziehen oder die Pfeiltasten verschieben die Gruppe als Block;
* die Befehle der Stapelreihenfolge (**In den Vordergrund** …) verschieben die ganze Gruppe und halten
  ihre Elemente beieinander: In eine Gruppe schiebt sich nie ein anderes Element dazwischen;
* **Duplizieren** und **Einfügen** einer ganzen Gruppe erzeugen eine neue, eigene Gruppe; die Kopie
  eines einzelnen Elements einer Gruppe gehört zu keiner Gruppe.

Um an einem Element einer Gruppe zu arbeiten, ohne sie zu verlassen, **doppelklicken** Sie darauf: Das
Element wird aus der Auswahl herausgeholt, und Verschieben, Größenänderung oder die Eigenschaften gelten
für dieses allein, bis Sie etwas anderes auswählen (die Gruppe ist dann wieder eine). Gruppieren Sie
Elemente erneut, die schon zu Gruppen gehören, vereint das sie in einer Gruppe.

**Strg+Umschalt+G** (**Gruppierung aufheben**) löst die Gruppen der Auswahl auf: Die Elemente bleiben, wo
sie sind, und bleiben ausgewählt. Beide Befehle sind ein Schritt von **Rückgängig**.

Ein **ausgeblendetes** Element einer Gruppe folgt der Gruppe, wenn sie als Ganzes verschoben wird, sodass
es beim erneuten Einblenden an seinem Platz ist; es bleibt, wo es ist, wenn nur ein Element verschoben
oder in der Größe geändert wird. Ein **gesperrtes** Element bleibt an seinem Platz, wenn die Gruppe sich
bewegt, die anderen bewegen sich um es herum: Um eine Gruppe mit einem gesperrten Element zu verschieben,
fassen Sie ein anderes Element von ihr an (das gesperrte anzufassen bewegt nichts).

Gruppen werden in der Projektdatei gespeichert und bewirken auf der Disc nichts: Sie werden nicht
gebrannt.

### Raster, Einrasten und Sicherheitsbereiche

Mit der Schaltfläche **Ansicht** unten im Fenster:

* **Raster** (**Strg+'**) zeichnet ein Raster über das Menü, um nach Augenmaß auszurichten. Wenn Sie so
  weit herauszoomen, dass seine Linien weniger als 6 Bildschirmpixel auseinanderliegen würden, werden
  sie nicht gezeichnet, aber das Raster wirkt weiterhin.
* **Rasterweite** ist der Abstand zwischen zwei Rasterlinien und die Schrittweite des Einrastens: **5**,
  **10** (der Anfangswert), **20** oder **40** Pixel des Menüs. Sie gilt für jedes geöffnete Menü und wird
  für die nächsten Menüs und die nächsten Sitzungen gespeichert (sie ist eine Einstellung, kein Teil des
  Projekts).
* **Einrasten**: Während Sie ein Element verschieben oder seine Größe ändern, wird es von dem angezogen,
  was auf dem Menü liegt, und vom Raster, wo nichts in der Nähe ist (siehe unten).
* **Sicherheitsbereiche**: zwei Rahmen. Manche Fernseher schneiden die Bildränder ab: Halten Sie
  Schaltflächen im äußeren Rahmen (93 % des Bildschirms, der „Aktionsbereich“) und Texte im inneren
  (90 %, der „Titelbereich“).

**Was ein Element anzieht.** Kommt das Element, das Sie verschieben, auf **6 Bildschirmpixel** an eine
Linie heran, springt es darauf, und eine **rosa Linie** quer über das Menü zeigt, woran es liegt, bis Sie
die Maus loslassen. Sechs Pixel des Bildschirms, nicht des Menüs: Das Gefühl ist bei jedem Zoom
dasselbe (bei 50 % sind das 12 Pixel des Menüs, bei 200 % sind es 3). Die Linien sind:

* der **linke Rand, die Mitte und der rechte Rand** der anderen Elemente sowie ihr oberer Rand, ihre
  Mitte und ihr unterer Rand (ein linker Rand geht ebenso zu einem rechten Rand wie zu einem anderen
  linken);
* dieselben Linien des **Rahmens des Menüs**: seine Ränder und seine beiden Mittellinien;
* die **Sicherheitsbereiche**, nur solange sie angezeigt werden;
* die **Hilfslinien** des Menüs, nur solange die [Lineale](#lineale-und-hilfslinien) angezeigt werden.

Jede Richtung ist für sich: Ein Element kann quer auf eine Linie treffen und längs auf keine. Sind mehrere Linien in Reichweite, gewinnt die nächste. Gibt es keine, landet das Element auf
dem **Raster**. Ein **gesperrtes** Element zieht die anderen an (es ist auf dem Bildschirm und eine gute
Referenz); ein **ausgeblendetes** nicht. Das Element, das Sie verschieben, oder die, die Sie mit ihm
verschieben, ziehen sich nie selbst an. Ein Element bleibt immer innerhalb des Rahmens.

Wenn Sie die **Größe ändern**, wird der Rand, an dem Sie ziehen, auf dieselbe Weise angezogen (von den
Linien quer oder längs, die er erreichen kann) und zeigt seine rosa Linie; die anderen Ränder bleiben, wo
sie sind.

**Mehrere Elemente auf einmal.** Eine Auswahl oder eine Gruppe bewegt sich als **ein Kasten**: Der Kasten,
der alle Elemente enthält, rastet ein (an einer Linie oder am Raster) und wird im Rahmen gehalten, und
jedes Element bewegt sich um denselben Abstand. Ist dieser Kasten größer als das Menü (eine Form darf über
das Menü hinausragen), wird er an den oberen oder linken Rand des Menüs gelegt, aber nicht weiter, als die
Prüfungen es erlauben: Ein Element, das sie annehmen, wenn Sie die Maus drücken, wird nach dem Ziehen
nicht abgelehnt. Die Elemente behalten ihre Anordnung untereinander, auch wenn sie nicht auf dem Raster
liegen. Ein **gesperrtes** Element der Auswahl bleibt, wo es ist, und nimmt am Kasten nicht teil.

Ist **Einrasten** aus, ist alles aus: keine Linie, kein Raster, das Element geht dorthin, wo die Maus ist
(es kann den Rahmen trotzdem nicht verlassen). Die Pfeiltasten ändern sich nicht.

Nichts davon wird gebrannt: Es hilft Ihnen nur im Editor.

### Lineale und Hilfslinien

**Ansicht › Lineale und Hilfslinien** (**Strg+R**) zeigt ein **Lineal** am oberen und eines am linken Rand
des Menüs. Sie sind in Pixeln des Menüs eingeteilt, mit einer Zahl in Abständen, die vom Zoom abhängen
(alle 100 Pixel bei 50 %, alle 50 bei 100 % …), und auf jedem folgt eine Marke der Maus. Der hellere Teil
eines Lineals ist das Menü. Die Lineale gelten für jedes geöffnete Menü, auch für die Menüs, die Sie
später öffnen; sie werden nicht für die nächste Sitzung gespeichert (sie starten ausgeblendet) und
verschwinden während der **Simulation**, die das Menü abspielt, und kommen mit ihm zurück.

Eine **Hilfslinie** ist eine Linie quer über das ganze Menü, die Sie von Hand legen, um Dinge
auszurichten: Sie wird in Cyan über das Menü gezeichnet und zieht die Elemente an, die Sie verschieben
(siehe [oben](#raster-einrasten-und-sicherheitsbereiche)). Es gibt zwei Arten, **horizontale** und
**vertikale**, so viele Sie möchten in jedem Menü.

* **Eine Hilfslinie erzeugen**: Drücken Sie die Maus auf einem Lineal und ziehen Sie aus ihm heraus. Eine
  horizontale Hilfslinie kommt aus dem oberen Lineal, eine vertikale aus dem linken. Beim Ziehen folgt die
  Hilfslinie der Maus, und ihre Position in Pixeln des Menüs steht daneben. Lassen Sie die Maus über dem
  Menü los, um sie zu erzeugen. **Esc** bricht ab. Eine Hilfslinie, die zurück über dem Lineal oder
  jenseits des Menüs losgelassen wird, wird nicht erzeugt.
* **Wo sie landet**: auf dem **Raster**, solange Einrasten an ist (in der Rasterweite), auf dem Pixel
  unter der Maus, wenn Einrasten aus ist. Zwei Hilfslinien derselben Richtung liegen nie am selben Ort.
* **Eine Hilfslinie verschieben**: Drücken Sie die Maus darauf, innerhalb von 3 Bildschirmpixeln (bei
  jedem Zoom gleich), und ziehen Sie; der Zeiger zeigt, dass Sie sie halten. Sie folgt dem Raster auf
  dieselbe Weise. Eine Hilfslinie hat Vorrang vor den Elementen, die sie kreuzt: Darauf zu drücken wählt
  sie nicht aus und verschiebt sie nicht. Die Ausnahme ist der **Größengriff** eines ausgewählten
  Elements: Er behält die Maus, damit eine Hilfslinie am Rand eines Elements nicht seine Griffe
  wegnimmt.
* **Eine Hilfslinie entfernen**: Ziehen Sie sie zurück auf ein Lineal oder aus dem Menü hinaus und lassen
  Sie los.
* **Hilfslinien löschen** (**Ansicht › Hilfslinien löschen**) entfernt jede Hilfslinie des Menüs, in dem
  Sie sind. Es ist ausgegraut, solange dieses Menü keine Hilfslinie hat und während der Simulation.

Jede erzeugte, verschobene, entfernte oder gelöschte Hilfslinie ist ein eigener Schritt von
**Rückgängig**. Solange die Lineale ausgeblendet sind, werden die Hilfslinien weder gezeichnet noch
behandelt und ziehen nichts an; werden die Lineale wieder gezeigt, sind sie wieder da. Eine Hilfslinie,
die außerhalb des Rahmens des Menüs liegt (nachdem die Auflösung geändert wurde), bleibt erhalten, wird
aber nicht gezeichnet und zieht nichts an.

Hilfslinien gehören zu ihrem Menü: Sie werden in der Projektdatei gespeichert, mit einem Menü kopiert und
von **Rückgängig** zurückgebracht. Sie bewirken auf der Disc nichts: Sie werden nicht gebrannt. Der
[Android-Editor](../../advanced-guide/11-android.md) (auf Englisch) behält sie im Projekt, ohne sie
anzuzeigen oder zu bearbeiten.

## Ebenen

Die **Ebenenliste** zeigt die Elemente des geöffneten Menüs in einer Liste, das vorderste oben: Sie
liest sich wie der Stapel der Elemente auf dem Menü, von vorn nach hinten. Sie steht im linken Bereich,
unter den Menüs und den Titeln; zeigen oder verbergen Sie sie mit **Ansicht › Ebenenbereich**. Sie folgt
dem Menü, das im Editor gezeigt wird.

Jede Zeile hat das Symbol der Art des Elements (Schaltfläche, Text, Bild oder Form), seinen Namen, ein
**Auge** und ein **Schloss**. Ein Element ohne eigenen Namen wird nach dem benannt, was es zeigt: die
Beschriftung einer Schaltfläche, die erste Zeile eines Textes, die Datei eines Bildes, die Art einer
Form. Die Schaltfläche mit dem Trichter über der Liste behält nur die Zeilen, deren Name oder Art das
enthält, was Sie eingeben (**Esc** schließt das Feld). Die letzte Zeile, **Hintergrund**, öffnet die
[Einstellungen des Hintergrunds](#der-hintergrund).

* **Auswählen**: Klicken Sie auf eine Zeile, um das Element im Menü auszuwählen; **Strg**+Klick fügt eine
  Zeile der Auswahl hinzu oder nimmt sie heraus, **Umschalt**+Klick wählt die Zeilen zwischen zwei Klicks
  aus. Die Auswahl des Menüs wird auch in der Liste gezeigt, sodass beide übereinstimmen, auch nach
  **Gruppieren**, **Gruppierung aufheben** oder **Rückgängig**. Die einzige Zeile, die ausgewählt sein
  kann, ohne dass das Menü folgt, ist die eines ausgeblendeten Elements (das Menü kann es nicht
  auswählen): Sie bleibt hervorgehoben, bis es wieder gezeigt wird, dann verschwindet die
  Hervorhebung, da im Menü nichts ausgewählt ist.
* **Auge**: Klicken Sie darauf, um das Element auszublenden oder wieder zu zeigen. Ein ausgeblendetes
  Element ist in der Liste abgedunkelt, und die Liste ist der Weg zu ihm zurück, da ein ausgeblendetes
  Element im Menü nicht ausgewählt werden kann. Zeigt man auf das Auge, sagt es, was der Klick bewirkt.
* **Schloss**: Klicken Sie darauf, um das Element zu sperren oder zu entsperren, wie mit **Gesperrt** in
  den Eigenschaften.
* **Umbenennen**: Doppelklicken Sie auf einen Namen oder wählen Sie die Zeile aus und drücken Sie
  **F2**; geben Sie den neuen Namen ein und drücken Sie die **Eingabetaste** (**Esc** bricht ab). Lassen
  Sie den Namen leer, erhält das Element den Namen zurück, den es von selbst zeigt. Der Name ist nur für
  Sie: Er wird nicht gebrannt.
* **Neu anordnen**: Ziehen Sie eine Zeile zwischen zwei andere; eine Linie zeigt, wo sie landet. Wählen
  Sie vorher mehrere Zeilen aus, um sie zusammen zu verschieben; sie behalten ihre Reihenfolge. Ganz unten
  abgelegt, geht ein Element in den Hintergrund.
* **Duplizieren und löschen**: Die zwei Schaltflächen in der Kopfzeile der Liste, vor dem Trichter,
  duplizieren oder löschen die ausgewählten Elemente, wie **Strg+D** und **Entf** im Menü. Ein Rechtsklick
  auf die Liste öffnet die Befehle des Menüs: ausschneiden, kopieren, einfügen, duplizieren, löschen, alles
  auswählen, ausrichten, gruppieren, Gruppe lösen, die Stelle im Stapel, ausblenden oder anzeigen und
  sperren oder entsperren. Auch so wird ein ausgeblendetes Element wieder angezeigt: Wählen Sie zuerst seine
  Zeile aus.

Jede Änderung in der Liste ist ein eigener Schritt von **Rückgängig**, wie dieselbe Änderung im Menü.

Eine [Gruppe](#gruppieren) ist eine Zeile, unter der ihre Elemente stehen (mit dem Pfeil auf- oder
zuklappen). Das Auge und das Schloss der Gruppenzeile gelten für jedes Element der Gruppe; sind die
Elemente verschieden, zeigen sie ein halbes Symbol, und ein Klick blendet dann alle aus oder sperrt alle.
Eine Gruppenzeile wird im Menü als Ganzes ausgewählt und lässt sich nicht umbenennen. In der Liste
bewegen sich Elemente untereinander, und die Elemente einer Gruppe bleiben in ihr: Ein Element zwischen
die Elemente einer Gruppe zu legen oder ein Element einer Gruppe außerhalb von ihr, wird abgelehnt (die
Linie erscheint nicht). **Gruppieren** und **Gruppierung aufheben** sind die Wege, zu ändern, wer in
einer Gruppe ist.

Die Liste ist während der Simulation nicht verfügbar (sie ist ausgegraut). Ebenen sind nur eine Hilfe des
Editors: Gebrannt wird das Menü so, wie die Liste es angibt.

## Kopieren, einfügen, duplizieren

* **Strg+C**, **Strg+X** und **Strg+V** kopieren, schneiden aus und fügen Elemente ein, innerhalb eines
  Menüs, von einem Menü zum anderen und sogar zwischen zwei Projekten in zwei BDStyler-Fenstern.
* **Strg+D** dupliziert die Auswahl, leicht versetzt. Eine duplizierte oder eingefügte [Gruppe](#gruppieren)
  ist eine neue, vom Original getrennte Gruppe.
* Alles lässt sich mit **Strg+Z** rückgängig machen, so oft Sie möchten, und mit **Strg+Y**
  wiederherstellen.

## Texte

Ein Text hat seinen **Inhalt** auf der Registerkarte **Eigenschaften** und sein Aussehen auf der
Registerkarte **Stil**:

* **Inhalt**: der Text selbst; die **Eingabetaste** beginnt eine neue Zeile, und die **Tab**-Taste geht zum
  nächsten Feld, statt einen Tabulator zu schreiben.
* **Schriftart**, **Größe**, **Fett**, **Kursiv**.
* **Farbe**: Klicken Sie auf das Farbfeld, um eine Farbe mit ihrer Deckkraft zu wählen.
* **Ausrichtung**: **Links**, **Zentriert** oder **Rechts**, innerhalb des Textrahmens. Der Text beginnt
  oben in seinem Rahmen.
* **Kontur** und **Konturstärke**: eine Linie in der gewählten Farbe um jeden Buchstaben, 0 bis 50 Pixel
  breit; bei 0 gibt es keine Kontur. Eine dunkle Kontur hält einen hellen Text auf jedem Foto lesbar.
* **Schatten**: Setzen Sie das Häkchen, um einen [Schatten](#schatten) unter den Text zu legen.

Die Schriftarten sind die Ihres Computers. Das Menü wird beim Erstellen der Disc in Bilder gezeichnet,
der Player braucht also keine Schriftart; ein Projekt, das auf einem anderen Computer ohne diese
Schriftart geöffnet wird, zeigt jedoch eine andere.

## Bilder

**Datei** und **Skalierung** stehen auf der Registerkarte **Eigenschaften**, **Deckkraft** auf der Registerkarte **Stil**:

* **Datei**: das Bild, mit der Schaltfläche **…** zum Durchsuchen. Bilder mit Transparenz (PNG) behalten sie.
* **Skalierung**: **Füllen (beschneiden)**, **Einpassen** oder **Strecken**, wie beim Hintergrund.
* **Deckkraft**: von 0 bis 100 %. Bei 100 % wird das Bild gezeigt, wie es ist; darunter scheint durch, was
  unter ihm liegt, für ein Wasserzeichen oder ein Foto, das den Blick nicht auf sich ziehen soll; bei 0 %
  wird es gar nicht gezeichnet.

## Formen

**Typ** und **Drehung** stehen auf der Registerkarte **Eigenschaften**, der Rest auf der Registerkarte
**Stil**:

* **Typ**: eine der fünfzehn Formen.
* **Drehung**: ein beliebiger Winkel von 0 bis 359 Grad, im Uhrzeigersinn, um einen Pfeil in eine andere
  Richtung zu drehen oder einen Stern zu neigen. Siehe [Eine Form drehen](#eine-form-drehen).
* **Füllung**: die Farbe innen, mit ihrer Deckkraft: Ein halbtransparentes dunkles Rechteck hinter einem
  Text macht ihn auf jedem Foto lesbar.
* **Kontur** und **Stärke**: der Rand.
* **Eckenradius**: abgerundete Ecken, für Rechtecke und Sprechblasen.
* **Farbverlauf**: Setzen Sie das Häkchen, damit das Innere der Form von der Farbe der **Füllung** zur
  **Endfarbe** verläuft, die Deckkraft eingeschlossen (ein Verlauf zu einer transparenten Farbe blendet
  aus). **Verlaufswinkel** gibt seine Richtung an, von 0 bis 359 Grad: Bei 0° verläuft er von links nach
  rechts, bei 90° von oben nach unten, bei 180° von rechts nach links. Der Verlauf dreht sich mit der
  Form, und der Rand behält seine eigene Farbe.
* **Schatten**: Setzen Sie das Häkchen, um einen [Schatten](#schatten) unter die Form zu legen.

### Eine Form drehen

Eine Form dreht sich um die Mitte ihres Kastens, des Rechtecks, das **X**, **Y**, **Breite** und **Höhe**
angeben. Der Kasten selbst dreht sich nicht, eine gedrehte Form kann also über ihn hinausragen; was über
das Menü hinausragt, wird auf der Disc abgeschnitten, auch wenn der Editor es um das Menü herum zeigt.
Der Rahmen und die Griffe der Auswahl drehen sich mit der Form: Ziehen Sie einen Griff, um die Größe der
Form entlang ihrer eigenen Seiten zu ändern.

Eine **Vierteldrehung** (90 oder 270 Grad) wird nach dem Kasten behandelt, den die Form dann ausfüllt,
ein breiter Kasten, der zu einem hohen geworden ist: Diesen Kasten zeigen dann **X**, **Y**, **Breite**
und **Höhe**; er bleibt im Menü (an dessen oberem oder linkem Rand, wenn er größer als das Menü ist),
rastet ein, und nach ihm richten sich die Befehle von **Ausrichten**. Bei jedem anderen Winkel gilt all
das für den Kasten der Form, bevor sie gedreht wird, und eine Größenänderung wird nicht von den Linien
des Menüs angezogen.

Bei einem solchen Winkel lässt sich eine lange Form nicht immer an einen Rand des Menüs bringen: Ein
langes, schmales Rechteck, das um 80 Grad gedreht ist, bleibt weit vor dem linken und dem rechten Rand
stehen, denn im Menü bleibt der Kasten, den die Form vor der Drehung hat. Aus demselben Grund vergrößern
manche Griffe die Form nicht, selbst auf der gegenüberliegenden Seite, wenn dieser Kasten einen Rand des
Menüs berührt: Schieben Sie die Form zuerst vom Rand weg. Eine Änderung des Winkels verschiebt eine Form
nie: Ragt sie danach über das Menü hinaus, wird sie dort abgeschnitten, und die Disc kann trotzdem
erstellt werden.

Rechtecke und Ellipsen drehen sich wie die anderen Formen. In einem Projekt, das mit einer früheren
Version von BDStyler erstellt wurde, sehen die Formen aus wie zuvor: Eine Form, die um eine
Vierteldrehung gedreht war, ist an derselben Stelle, und ein Rechteck oder eine Ellipse, die sich damals
nicht drehten, hat wieder die Drehung 0.

## Schatten

Ein Text, eine Form oder die Beschriftung einer Schaltfläche kann einen Schatten werfen: den eigenen Umriss in
einer einzigen Farbe, versetzt und unscharf, darunter gezeichnet. Setzen Sie in seinen Eigenschaften das Häkchen bei
**Schatten**, und stellen Sie dann ein:

* **Schattenfarbe**: die Farbe des Schattens, mit ihrer Deckkraft. Anfangs ist ein Schatten schwarz, mit
  60 %.
* **Horizontaler Versatz** und **Vertikaler Versatz**: wie weit der Schatten nach rechts und nach unten
  verschoben ist, von −200 bis 200 Pixel. Eine negative Zahl verschiebt ihn nach links oder nach oben; 0
  und 0 lassen ihn genau unter dem Element, wo eine Unschärfe ihn zu einem Lichthof macht.
* **Unschärfe**: über wie viele Pixel der Rand des Schattens ausläuft, von 0 bis 50; bei 0 ist der Rand
  scharf.

Der Schatten eines Textes oder einer Beschriftung folgt seinen Buchstaben, mit ihrer Kontur, wenn sie eine
haben; der Schatten einer Form folgt der Form, so wie sie gedreht ist, mit ihrem Rand. Ein Schatten scheint
durch ein Element hindurch, das nicht deckend ist.

Schatten und Kontur eines Textes oder einer Form werden um ihr Element herum gezeichnet: Sie können über
seinen Rahmen hinausragen, und über das Menü, wo sie abgeschnitten werden. Sie zählen nicht, wenn das
Element verschoben, eingerastet oder ausgerichtet wird, und ein Klick auf sie wählt es nicht aus. Wie der Rest
des Menüs gehören sie zu seinem Hintergrundbild, in voller Farbe. Die der
[Beschriftung einer Schaltfläche](07-buttons.md#kontur-und-schatten-der-beschriftung) gehören dagegen zu den
Bildern der Schaltfläche: Sie werden an ihren Rändern abgeschnitten und teilen sich die Farben der
Schaltflächen ([Menus in depth](../../advanced-guide/04-menus-in-depth.md), auf Englisch).

## Das Pop-up-Menü eines Titels

Ein Titel kann ein eigenes Menü haben, das sich über dem Film öffnet: sein **Pop-up-Menü**, eine
experimentelle Funktion.

![Das Pop-up-Menü des Titels „Tag 1“ im Editor: eine dunkle Leiste mit einer Zeile für den Ton, einer für die Untertitel, einer für die Kapitel und einer für die anderen Videos, über der grauen Fläche, die für den Film steht](../../images/de/popup-menu.webp)

Seine Befehle stehen beim Titel, nicht in der Liste der Menüs:
[Videos und Titel](05-videos-and-titles.md#pop-up-menü) sagt, wie Sie es erstellen, öffnen und entfernen. Ist
es im Editor geöffnet, sind seine Texte, Bilder, Formen, Schaltflächen, Ebenen und Hilfslinien die eines jeden
Menüs, und **Strg+Z** ebenso. Das ist anders:

* **Der Film ist dahinter.** Der Editor zeigt an seiner Stelle eine dunkelgraue Fläche, die nie gebrannt wird.
  Das Menü hat weder Hintergrund noch Musik: Seine Eigenschaften bieten sie nicht an. Lassen Sie den größten
  Teil des Bildes frei, und legen Sie die Texte und die Schaltflächen auf eine Form, etwa die dunkle Leiste
  des fertigen Menüs: Sie müssen über einer hellen Szene ebenso lesbar sein wie über einer dunklen. Die
  Leiste und die Namen der Zeilen dieses Menüs sind [gesperrt](#sichtbar-und-gesperrt): Entsperren Sie sie,
  um sie zu verschieben.
* **Es bekommt keinen Namen.** BDStyler nennt es **Pop-up-Menü von „Film“**, nach seinem Titel, dessen Zeile
  im linken Bereich ausgewählt ist, solange das Menü im Editor ist. Es kann nicht das Hauptmenü sein, und
  keine Schaltfläche kann dorthin führen: Nur die Taste der Fernbedienung öffnet es.
* **Seine Schaltflächen dürfen sich nicht überlappen.** Das Format der Discs verbietet es, und die Prüfungen
  lehnen die Disc ab, bis sie auseinandergerückt sind. Lassen Sie **8 Pixel oder mehr** zwischen zwei
  Schaltflächen, oder gar nichts: Wo sie sich fast berühren, kann die Disc nicht zeigen, was dazwischen
  gezeichnet ist (die Leiste zum Beispiel), und die Prüfungen warnen Sie davor.
* **Seine Schaltflächen, Texte, Formen und Bilder teilen sich 254 Farben**, während der Hintergrund eines
  gewöhnlichen Menüs alle seine Farben behält. Einfarbige Flächen und Texte leiden nicht darunter; ein Foto,
  ein Farbverlauf oder ein breiter Schatten kann Stufen zeigen.
* **Es fasst etwa hundert Schaltflächen**, alle gleichzeitig auf dem Bildschirm. Das fertige Menü bleibt in
  dem, was das Format erlaubt; ein eigenes Menü, das darüber hinausgeht, wird zu Beginn der Kompilierung
  abgelehnt, mit dem Hinweis, was zu tun ist.

## Die Farben des ganzen Projekts

**Farbpalette…**, auf der Registerkarte **Stil**, wenn nichts ausgewählt ist (klicken Sie auf einen leeren
Teil des Menüs), listet jede Farbe, die die Menüs verwenden, jeweils mit dem, was sie färbt, und eine
Vorschau eines Menüs. Wenn Sie „Palette“ in die [Befehlssuche](04-the-window.md#die-titelleiste) eingeben,
öffnet sie sich ebenfalls.

![Die Farbpalette einer Serie: die drei Farbvarianten ihrer Vorlage, jede Farbe der Menüs mit dem, was sie färbt, und das Hauptmenü in diesen Farben](../../images/de/color-palette.webp)

* Klicken Sie auf eine Farbe, um sie zu ändern: Sie ändert sich **überall**, wo sie verwendet wird, in
  jedem Menü, und jedes Element behält seine Deckkraft.
* Bei einem Projekt aus einer Vorlage stehen auch die **Farbvarianten** der Vorlage zur Wahl: Ein Klick
  färbt alle Menüs in einer anderen Variante neu. Ein Element, das Sie selbst in einer anderen Farbe
  gefärbt haben, behält sie. Ein [Pop-up-Menü](#das-pop-up-menü-eines-titels) bleibt dunkel: Nur seine
  ausgewählten Schaltflächen folgen der Variante.
* Die Farbe einer Kontur, eines Schattens oder des Endes eines Farbverlaufs gehört nur zu den Farben der
  Menüs, solange dieser Effekt an ist. Ist er aus (eine Kontur von 0 Pixeln, kein Häkchen bei **Schatten**
  oder **Farbverlauf**), wird sie nicht aufgelistet, und weder eine Farbänderung noch eine Farbvariante
  rührt sie an.

Die ganze Änderung ist ein einziger Schritt von **Strg+Z**.

## Ihrem Projekt die Menüs einer Vorlage geben

Ein schon erstelltes Projekt kann die Menüs einer Vorlage übernehmen (einer von BDStyler oder einer
eigenen), ohne dass Sie neu anfangen: Seine Videos bleiben, mit ihren Namen, Spuren, Kapiteln und
Einstellungen.

1. Öffnen Sie das Projekt und klicken Sie auf **Datei**, dann auf **Neu**.
2. Wählen Sie eine Vorlage und eine ihrer Farbvarianten und klicken Sie auf **Auf offenes Projekt
   anwenden** (neben **Projekt anlegen**).
3. Ein Fenster zeigt, welches Video welchen Platzhalter der Vorlage einnimmt, in der Reihenfolge des
   Projekts; **Nach oben** und **Nach unten** ändern sie. Es sagt auch, was die Änderung bewirkt: welche
   Menüs ersetzt werden, für welche Videos die Vorlage keinen Platzhalter hat und was aus den Kapitelmenüs
   wird.
4. Klicken Sie auf **Anwenden**. **Strg+Z** stellt das Projekt von vorher wieder her.

* **Alle Menüs der Disc werden ersetzt** durch die der Vorlage, mit ihren Bildern und Texten. Der Name des
  Projekts und die Einstellungen der Disc bleiben.
* Der **Titel** auf dem Hauptmenü und seine **Musik** bleiben, auch wenn die Vorlage eigene hat, sofern Sie
  ihre Kästchen nicht abwählen. Ein Titel, der für den der Vorlage zu lang ist, wird kleiner geschrieben,
  und das Fenster sagt es, wenn er trotzdem abgeschnitten würde. Ein Titel, der den Namen eines Videos
  zeigt, wird nicht übernommen.
* Was das **Hauptmenü** [an seinem Ende](#was-nach-einem-menü-geschieht) tut, und nach welcher Zeit, bleibt
  ebenfalls erhalten. Die Enden der anderen Menüs verschwinden mit ihnen, und das Fenster nennt sie.
* Ein **Platzhalter ohne Video** wird mit seinen Schaltflächen entfernt, sofern Sie **Platzhalter ohne Video
  entfernen** nicht abwählen. Ein **Video ohne Platzhalter** bleibt auf der Disc, ohne Schaltfläche in den
  Menüs (außer für eine Schaltfläche **Alle abspielen**, die es auch abspielt).
* Ein [von BDStyler erzeugtes Kapitelmenü](05-videos-and-titles.md#kapitel) wird im Stil der Vorlage neu
  erzeugt, wenn diese ein Kapitelmenü für das Video hat; sonst wird es entfernt, und das Fenster sagt es:
  **Kapitelmenü erzeugen** erstellt es neu.
* Ein **Video ohne Kapitel** bekommt welche, über seine Länge verteilt, wenn die Menüs der Vorlage
  Kapitelschaltflächen dafür haben; das Fenster sagt es.
* [Pop-up-Menüs](05-videos-and-titles.md#pop-up-menü), die Sie geändert haben, bleiben (eine Schaltfläche,
  die ein entfallenes Menü zeigte, zeigt das gleichnamige Menü, sonst das Hauptmenü); die fertigen werden
  in den Farben der neuen Menüs neu erstellt, mit der Kontur und dem Schatten, die ihre Schaltflächen hatten.
  Ein Video ohne Pop-up-Menü bekommt ein fertiges, wenn die Vorlage welche hat (**Pop-up-Menü entfernen**
  nimmt es wieder weg).

## Ihre Menüs als Vorlage speichern

**Datei › Als Vorlage speichern** bewahrt die Menüs des Projekts mit ihren Bildern und ihrer Musik als
eigene Vorlage auf. Sie erscheint dann auf den Seiten **Start** und **Neu**, neben den Vorlagen von
BDStyler. Im Fenster, das nach dem Namen fragt, behält ein Kästchen unter **Bilder und Musik** eine Datei als
**Verknüpfung**, statt sie nur zu kopieren: Jedes neue Projekt liest die Datei dann so, wie sie ist (zum
Beispiel ein Vorschaubild, das für jede Disc neu erstellt wird). Ein
[Video hinter einem Menü](#ein-video-hinter-einem-menü) wird nicht übernommen: Das Menü bekommt stattdessen
seine einfarbige Hintergrundfarbe. Die Pop-up-Menüs der Titel gehören nicht zur Vorlage: Ihre Schaltflächen
sind die Spuren und die Kapitel Ihrer Videos. Eine
[Foto-Diashow](05-videos-and-titles.md#foto-diashows-experimentell) wird wie jedes Video zu einem leeren
Platzhalter. Für eine Vorlage mit mehr Titeln, als Sie Videos haben,
[fügen Sie leere Platzhalter hinzu](05-videos-and-titles.md#einen-leeren-platzhalter-hinzufügen). Siehe
[Templates](../../advanced-guide/05-templates.md) (auf Englisch), um eine Vorlage an jemand anderen
weiterzugeben.

Weiter: [Schaltflächen](07-buttons.md).
