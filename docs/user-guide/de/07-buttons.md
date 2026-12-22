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

**Eckenradius** rundet die Ecken ab, für alle drei Zustände. Um alle Schaltflächen des Menüs in einem
Zustand zu sehen, verwenden Sie **Ansicht** unten im Fenster: **Normalzustand**, **Ausgewählter Zustand**
oder **Aktivierter Zustand**.

> [!TIP]
> Lassen Sie den Zustand **Ausgewählt** deutlich hervortreten: eine andere Hintergrundfarbe oder ein
> dicker Rahmen. Auf einem Fernseher, vom Sofa aus gesehen, fällt eine dezente Änderung nicht auf.

## Was eine Schaltfläche tut: ihre Aktionen

Der Abschnitt **Aktionen beim Bestätigen** der Registerkarte **Eigenschaften** listet, was geschieht, wenn
der Zuschauer **OK** drückt. Die Schaltfläche **+** (**Aktion hinzufügen**) fügt eine hinzu; wählen Sie für
jede Aktion ihre Art:

| Aktion | Bewirkt | Einstellungen |
|---|---|---|
| **Keine Aktion** | nichts | |
| **Titel abspielen** | spielt einen Titel von Anfang an ab | **Titel** |
| **Zu einem Menü wechseln** | zeigt ein Menü | **Menü**; **(Hauptmenü)** folgt dem Hauptmenü, auch wenn Sie es später ändern |
| **Ab einem Kapitel abspielen** | spielt einen Titel ab einem seiner Kapitel ab | **Titel**, **Kapitel** |
| **Tonspur wählen** | wechselt die Tonspur | **Tonspur**: ihre Nummer auf der Disc |
| **Untertitel wählen** | zeigt eine Untertitelspur oder keine | **Untertitel**: ihre Nummer oder **Aus** |

Eine Schaltfläche kann Aktionen kombinieren: **Tonspur wählen** 2, dann **Untertitel wählen** 1, dann
**Titel abspielen**: Der Zuschauer bekommt den Film in der zweiten Sprache mit den ersten Untertiteln.
Die Reihenfolge der Liste spielt für die Einstellungen keine Rolle, aber:

* eine Schaltfläche macht **einen einzigen Sprung**: Nur das erste **Abspielen** oder **Wechseln** wird
  behalten, und die Prüfungen sagen es, wenn es mehr gibt;
* die Spurnummern sind die der Spalte **Auf der Disc** auf der
  [Registerkarte Titel](05-videos-and-titles.md#tonspuren).

**Nach oben**, **Nach unten** und **Aktion löschen** ordnen Aktionen neu und entfernen sie. BDStyler fasst
die Aktionen einer Schaltfläche in einem Satz zusammen, etwa „Tonspur 2 wählen dann Titel „Film“
abspielen“.

### Die gewählte Sprache bleibt erhalten

Wählt eine Schaltfläche eine Tonspur oder Untertitel, merkt sich die Disc das: **Jeder danach gestartete
Titel** spielt diese Spur, wenn er eine Spur mit dieser Nummer hat. Ein Titel ohne sie spielt seine erste
Tonspur und seine eigenen Untertitel **Beim Start**. So funktioniert ein Menü „Sprachen“: Der Zuschauer
wählt einmal, und die ganze Disc folgt.

> [!NOTE]
> Die Disc merkt sich eine **Nummer**, keine Sprache. Ist „Spur 2“ in einem Titel Englisch und in einem
> anderen ein Kommentar, bekommt der Zuschauer dort den Kommentar. Geben Sie den Spuren aller Titel
> dieselbe Reihenfolge.

### Im Pop-up-Menü eines Titels

Die Schaltflächen eines [Pop-up-Menüs](05-videos-and-titles.md#pop-up-menü) haben dieselben Aktionen, mit
einigen Unterschieden:

* **Jede Schaltfläche schließt das Menü.** Eine Schaltfläche ohne Aktion tut nur das: Wo die anderen Menüs
  **Keine Aktion** sagen, steht hier **Menü schließen**.
* **Tonspur wählen** und **Untertitel wählen** wirken sofort auf den Film, der weiterläuft. Die Spuren sind
  die des Titels, in einer Liste mit ihren Nummern und ihren Sprachen. Die Wahl bleibt für die danach
  gestarteten Titel erhalten, wie oben. Hat der Titel diese Spur nicht mehr, lässt die Schaltfläche den Ton
  oder die Untertitel, wie sie sind, und die Prüfungen sagen es.
* **Ab einem Kapitel abspielen** geht bei demselben Titel dorthin, ohne den Film neu zu starten. Auch die
  Kapitel stehen in einer Liste, mit ihren Namen und ihren Zeitpunkten.
* **Zu einem Menü wechseln** sowie **Titel abspielen** oder **Ab einem Kapitel abspielen** bei einem anderen
  Titel verlassen den Film, wie es die Schaltflächen eines jeden Menüs tun.

## Zwischen Schaltflächen wechseln: die Navigation

Auf einem Player springen die Pfeiltasten der Fernbedienung von einer Schaltfläche zur nächsten. Für jede
Schaltfläche und jede Pfeiltaste speichert BDStyler die Schaltfläche, zu der sie führt.

* **Navigation des Menüs berechnen**, auf der Registerkarte **Navigation** einer Schaltfläche (oder des
  Menüs, wenn nichts ausgewählt ist), berechnet sie alle aus der Lage der Schaltflächen: ↓ führt zur
  nächsten Schaltfläche darunter, und so weiter. Führen Sie sie erneut aus, nachdem Sie Schaltflächen
  verschoben haben.
* Um eine von Hand zu ändern, hat die Registerkarte **Navigation** einer Schaltfläche eine Liste je
  Richtung (**Oben**, **Unten**, **Links**, **Rechts**); **(keine)** bedeutet, dass diese Pfeiltaste nichts
  tut.
* **Beim Öffnen des Menüs ausgewählt** macht diese Schaltfläche zu der, die beim Erscheinen des Menüs
  hervorgehoben ist (die **Standardschaltfläche** des Menüs).

**Ansicht › Navigationslinks** zeichnet Pfeile zwischen den Schaltflächen, und **Ansicht ›
Schaltflächennummern** nummeriert sie, damit Sie die Wege auf einen Blick prüfen können. Die beste Probe
ist die [Simulation](08-trying-the-disc.md): Gehen Sie mit den Pfeiltasten überallhin.

Die Prüfungen im Fenster **Disc kompilieren** warnen Sie vor einer Schaltfläche, die keine Pfeiltaste
erreicht.

## Video-Miniaturen

Der Abschnitt **Video-Miniatur** der Registerkarte **Eigenschaften** kann den oberen Teil einer
Schaltfläche für ein Bild aus einem Titel reservieren (**Quelltitel**, **Zeitpunkt**). Heute zeigt dieser
Bereich ein Wiedergabesymbol, im Editor und auf der Disc: Das Bild aus dem Video zu entnehmen ist für eine
spätere Version geplant. Für ein echtes Bild schon jetzt machen Sie mit einem Videoplayer ein Standbild
Ihres Videos, speichern es als PNG- oder JPEG-Datei und fügen es als **Bild** unter der Schaltfläche ein.

Den **Zeitpunkt** können Sie schon jetzt auf dem Bild wählen, statt ihn einzutippen: **Auf dem Bild
wählen…** unter dem Zeitpunkt öffnet das Bild des Quelltitels. Bewegen Sie sich darin wie bei den
[Kapiteln](05-videos-and-titles.md#kapitel-im-bild-setzen) (Schieberegler, Tasten, **‹** und **›**), oder
geben Sie einen Zeitpunkt ein, und klicken Sie dann auf **Dieses Bild wählen**. Die Wahl ist ein Schritt
für **Strg+Z**, und der Zeitpunkt ist der eines Bildes des Videos. Die Schaltfläche ist abgedunkelt, mit
dem Grund in ihrem Tooltip, bis die Schaltfläche einen Quelltitel hat, dessen Video analysiert wurde.

## Ausgeblendete Schaltflächen

Eine Schaltfläche, deren Kästchen **Sichtbar** nicht angehakt ist, wird weder gezeigt noch gebrannt. Die
Pfeiltasten der anderen Schaltflächen, die zu ihr führten, tun dann nichts mehr: Klicken Sie erneut auf
**Navigation des Menüs berechnen**. Die Prüfungen listen jede ausgeblendete Schaltfläche auf, falls eine
versehentlich ausgeblendet wurde.

Weiter: [Die Disc am Bildschirm ausprobieren](08-trying-the-disc.md).
