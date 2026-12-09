# 6. Menüs

Ein Menü ist ein Bildschirm der Disc: ein Hintergrund und darauf Texte, Bilder, Formen und
Schaltflächen. Sie gestalten es wie eine Folie: klicken, ziehen, tippen. Dieses Kapitel behandelt alles
außer den Schaltflächen, die [ein eigenes Kapitel](07-buttons.md) haben.

## Menüs verwalten

* **Start › Neues Menü** fügt ein leeres Menü hinzu.
* **Start › Umbenennen** und **Start › Löschen** wirken auf das Menü im Editor (auch unter **Entwurf ›
  Menü** und mit einem Rechtsklick auf ein Menü im linken Bereich).
* **Start › Hauptmenü** macht das angezeigte Menü zum **Hauptmenü**: dem Menü, das die Disc beim Start
  zeigt, das die Taste **Top Menu** der Fernbedienung zurückholt und zu dem „Zurück zum Hauptmenü“
  führt. Das Hauptmenü hat im linken Bereich einen ★. Eine Disc hat immer eines: das erste Menü, außer
  Sie wählen ein anderes.

Eine Disc kann beliebig viele Menüs haben: eines für die Kapitel, eines für die Sprachen, eines für die
Extras … Schaltflächen führen von einem zum anderen.

## Die Eigenschaften eines Menüs

Klicken Sie auf einen leeren Teil des Menüs (oder drücken Sie **Esc**): Der Bereich **Eigenschaften**
zeigt das Menü selbst.

* **Name**: der Name des Menüs in BDStyler. Der Zuschauer sieht ihn nicht.
* **Auflösung**: **1920 × 1080**, die Größe jedes Blu-ray-Menüs, das BDStyler brennt. Ein Projekt aus
  einer alten BDStyler-Version kann Menüs in 1280 × 720 haben: Sie lassen sich öffnen, aber nicht
  brennen. Wählen Sie für sie 1920 × 1080 und ordnen Sie dann ihre Elemente neu an.
* **Standardschaltfläche**: die Schaltfläche, die hervorgehoben ist, wenn das Menü erscheint; **(erste
  Schaltfläche)** bedeutet die erste Schaltfläche des Menüs.
* **Hintergrund** und **Musik**: siehe unten.

## Der Hintergrund

**Entwurf › Hintergrundfarbe** und **Entwurf › Hintergrundbild**, oder die Gruppe **Hintergrund** in den
Eigenschaften des Menüs, wo **Typ** anbietet:

* **Einfarbig**: eine Farbe für das ganze Menü.
* **Standbild**: ein Bild (PNG, JPEG, BMP, GIF, WebP oder TIFF), mit einer **Skalierung**:
  * **Füllen (beschneiden)**: Das Bild füllt das Menü; was über das Format 16:9 hinausgeht, wird
    abgeschnitten.
  * **Einpassen**: Das ganze Bild wird gezeigt, mit der Hintergrundfarbe drumherum, wenn sein Format
    nicht 16:9 ist.
  * **Strecken**: Das Bild wird auf das Menü gestreckt, notfalls verzerrt.
* **Video in Schleife**: angeboten, aber **noch nicht gebrannt**: Die Disc verwendet stattdessen die
  Hintergrundfarbe, und die Prüfungen sagen es.

Bestes Ergebnis: ein Bild mit 1920 × 1080 Pixeln oder größer im Format 16:9.

## Musik

Ein Menü kann Musik spielen, solange es angezeigt wird. In der Gruppe **Musik** der Eigenschaften des
Menüs wählt **Auswählen…** eine Tondatei (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA);
**Entfernen** nimmt sie wieder weg; ein Menü ohne Musik ist stumm.

Die Musik läuft in einer Schleife, solange das Menü angezeigt wird. Eine kurze Musik wird aneinandergereiht
wiederholt, damit sie mindestens fünf Minuten dauert.

> [!WARNING]
> **Menümusik ist experimentell.** Auf dem einzigen Player, der sie abgespielt hat, wurde der Bildschirm
> bei jedem Neustart der Musik ein paar Sekunden schwarz, und die Hervorhebung sprang zur ersten
> Schaltfläche zurück. Version 1.0 ändert, wie die Disc damit umgeht, aber seitdem hat sie kein Player
> abgespielt. Probieren Sie sie zuerst auf einer wiederbeschreibbaren Disc aus.

## Elemente hinzufügen

Die Registerkarte **Einfügen** (oder die Gruppe **Einfügen** auf **Start**) fügt hinzu:

| Element | Was es ist | Taste |
|---|---|---|
| **Text** | eine Zeile oder ein Absatz Text | **T** |
| **Bild** | eine Bilddatei: ein Logo, ein Foto, eine Zeichnung mit Transparenz (PNG) | |
| **Form** | eine farbige Form: Rechteck, Ellipse, Dreieck, Raute, Fünfeck, Sechseck, Achteck, Stern, Herz, Pfeil, Winkel, Parallelogramm, Kreuz, Banner, Sprechblase | |
| **Schaltfläche** | etwas, das der Zuschauer bestätigen kann: siehe [Schaltflächen](07-buttons.md) | **B** |

Das neue Element erscheint in der Mitte des sichtbaren Teils des Menüs, ausgewählt: Seine Eigenschaften
stehen rechts.

## Auswählen, verschieben, Größe ändern

* **Klicken** Sie auf ein Element, um es auszuwählen. **Strg**+Klick fügt ein Element der Auswahl hinzu
  oder entfernt es. Ziehen Sie über einen leeren Teil des Menüs, um alle Elemente in einem Rechteck
  auszuwählen. **Strg+A** wählt alles aus; **Esc** hebt die Auswahl auf.
* **Ziehen** Sie ein ausgewähltes Element, um es zu verschieben. Die **Pfeiltasten** verschieben es um
  einen Pixel, **Umschalt**+Pfeiltasten um zehn.
* **Ziehen Sie einen Griff** (die kleinen Quadrate um die Auswahl), um die Größe zu ändern.
* **Entf** löscht die Auswahl.
* **Doppelklicken** Sie auf ein Element, um zu seinem Hauptfeld im Bereich **Eigenschaften** zu springen
  (dem Text eines Textes, der Beschriftung einer Schaltfläche).

### Genaue Positionen

Die Gruppe **Geometrie** der Eigenschaften gibt die Position (**X**, **Y**: die linke obere Ecke, in
Pixeln, von der linken oberen Ecke des Menüs aus) und die Größe (**Breite**, **Höhe**) des Elements an.
Geben Sie Zahlen für ein genaues Layout ein. Das Menü misst 1920 × 1080 Pixel.

### Sichtbar und gesperrt

* **Sichtbar**: Entfernen Sie das Häkchen, um ein Element auszublenden. Ein ausgeblendetes Element wird im
  Editor nicht gezeigt und nicht gebrannt. Praktisch, um eine Variante auszuprobieren, ohne etwas zu
  löschen.
* **Gesperrt**: Ein gesperrtes Element lässt sich nicht versehentlich verschieben oder in der Größe
  ändern, etwa ein Hintergrundbild.

## Anordnen

### Ausrichten und verteilen

**Start › Ausrichten** öffnet die Liste:

* **Links ausrichten**, **Horizontal zentrieren**, **Rechts ausrichten**;
* **Oben ausrichten**, **Vertikal zentrieren**, **Unten ausrichten**;
* **Horizontal verteilen**, **Vertikal verteilen**: gleiche Abstände zwischen drei oder mehr Elementen;
  die beiden äußersten Elemente bleiben, wo sie sind.

Die Ausrichtungen gelten für die ganze Auswahl. Ein einzelnes Element richtet sich am Menü aus:
**Horizontal zentrieren** setzt es in die Mitte des Bildschirms.

### Stapelreihenfolge

Elemente liegen übereinander, das zuletzt hinzugefügte obenauf. Um das zu ändern:

| Befehl | Tastenkombination |
|---|---|
| **In den Vordergrund** | **Strg+Umschalt+]** |
| **Eine Ebene nach vorne** | **Strg+]** |
| **Eine Ebene nach hinten** | **Strg+[** |
| **In den Hintergrund** | **Strg+Umschalt+[** |

### Raster, Einrasten und Sicherheitsbereiche

Auf der Registerkarte **Ansicht**:

* **Raster** (**Strg+'**) zeichnet ein Raster über das Menü, um nach Augenmaß auszurichten.
* **Einrasten**: Verschobene und in der Größe geänderte Elemente landen auf Schritten von zehn Pixeln.
* **Sicherheitsbereiche**: zwei Rahmen. Manche Fernseher schneiden die Bildränder ab: Halten Sie
  Schaltflächen im äußeren Rahmen (93 % des Bildschirms, der „Aktionsbereich“) und Texte im inneren
  (90 %, der „Titelbereich“).

Nichts davon wird gebrannt: Es hilft Ihnen nur im Editor.

## Kopieren, einfügen, duplizieren

* **Strg+C**, **Strg+X** und **Strg+V** kopieren, schneiden aus und fügen Elemente ein, innerhalb eines
  Menüs, von einem Menü zum anderen und sogar zwischen zwei Projekten in zwei BDStyler-Fenstern.
* **Strg+D** dupliziert die Auswahl, leicht versetzt.
* Alles lässt sich mit **Strg+Z** rückgängig machen, so oft Sie möchten, und mit **Strg+Y**
  wiederherstellen.

## Texte

Die Eigenschaften eines Textes:

* **Inhalt**: der Text selbst; die **Eingabetaste** beginnt eine neue Zeile.
* **Schriftart**, **Größe**, **Fett**, **Kursiv**.
* **Farbe**: Klicken Sie auf das Farbfeld, um eine Farbe mit ihrer Deckkraft zu wählen.
* **Ausrichtung**: **Links**, **Zentriert** oder **Rechts**, innerhalb des Textrahmens. Der Text beginnt
  oben in seinem Rahmen.

Die Schriftarten sind die Ihres Computers. Das Menü wird beim Erstellen der Disc in Bilder gezeichnet,
der Player braucht also keine Schriftart; ein Projekt, das auf einem anderen Computer ohne diese
Schriftart geöffnet wird, zeigt jedoch eine andere.

## Bilder

* **Datei**: das Bild, mit **Durchsuchen**. Bilder mit Transparenz (PNG) behalten sie.
* **Skalierung**: **Füllen (beschneiden)**, **Einpassen** oder **Strecken**, wie beim Hintergrund.

## Formen

* **Form**: eine der fünfzehn Formen.
* **Füllung**: die Farbe innen, mit ihrer Deckkraft: Ein halbtransparentes dunkles Rechteck hinter einem
  Text macht ihn auf jedem Foto lesbar.
* **Kontur** und **Stärke**: der Rand.
* **Eckenradius**: abgerundete Ecken, für Rechtecke und Sprechblasen.
* **Drehung**: 0, 90, 180 oder 270 Grad, um einen Pfeil oder einen Winkel in eine andere Richtung zu
  drehen.

## Die Farben des ganzen Projekts

**Entwurf › Farbpalette** listet jede Farbe, die die Menüs verwenden, jeweils mit dem, was sie färbt, und
eine Vorschau eines Menüs.

![Die Farbpalette einer Serie: die drei Farbvarianten ihrer Vorlage, jede Farbe der Menüs mit dem, was sie färbt, und das Hauptmenü in diesen Farben](../../images/color-palette.png)

* Klicken Sie auf eine Farbe, um sie zu ändern: Sie ändert sich **überall**, wo sie verwendet wird, in
  jedem Menü, und jedes Element behält seine Deckkraft.
* Bei einem Projekt aus einer Vorlage stehen auch die **Farbvarianten** der Vorlage zur Wahl: Ein Klick
  färbt alle Menüs in einer anderen Variante neu. Ein Element, das Sie selbst in einer anderen Farbe
  gefärbt haben, behält sie.

Die ganze Änderung ist ein einziger Schritt von **Strg+Z**.

## Ihre Menüs als Vorlage speichern

**Datei › Als Vorlage speichern** bewahrt die Menüs des Projekts mit ihren Bildern und ihrer Musik als
eigene Vorlage auf. Sie erscheint dann auf den Seiten **Start** und **Neu**, neben den Vorlagen von
BDStyler. Siehe [Templates](../../advanced-guide/05-templates.md) (auf Englisch), um eine Vorlage an
jemand anderen weiterzugeben.

Weiter: [Schaltflächen](07-buttons.md).
