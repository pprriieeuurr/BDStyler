# 12. BDStyler unter Android

BDStyler läuft auch auf Android-Telefonen und -Tablets (Android 8 oder neuer, 64-Bit-Arm-Prozessor, den
fast jedes neuere Telefon hat). Es erstellt die Disc auf dem Telefon; das ISO-Abbild brennen Sie dann
auf einem Computer, denn Telefone haben keinen Blu-ray-Brenner.

> [!WARNING]
> Die schnelle Disc wurde auf einem Telefon ausprobiert. Der **Projekteditor** wurde noch nie auf einem
> Telefon benutzt, und auf einem Tablet wurde er nur beim Öffnen gesehen, in der dritten Beta von 2.0:
> Bewahren Sie eine Kopie eines Projekts auf, bevor Sie es auf dem Telefon überschreiben, und melden Sie
> bitte, was schiefgeht.

## Installieren

1. Öffnen Sie auf dem Telefon die [neueste Version](https://github.com/pprriieeuurr/BDStyler/releases/latest)
   und laden Sie `BDStyler-<version>-android-arm64.apk` herunter.
2. Öffnen Sie die heruntergeladene Datei. Android bittet einmal darum, Ihrem Browser (oder Ihrem
   Dateimanager) das Installieren unbekannter Apps zu erlauben: Erlauben Sie es, dann installieren Sie.

BDStyler kommt nicht aus Google Play, ist aber mit dem Schlüssel des Projekts signiert: Jede neue Version
installiert sich über die vorige und behält Ihre Daten.

## Schnell eine Disc aus Ihren Videos

Der Teil **Disc aus Videos** der App erstellt eine Disc mit ein paar Fingertipps:

1. **Videos auswählen**: bis zu acht Videos des Telefons, dann **OK**.
2. **Vorlage**: das Aussehen des Menüs, wie auf einem Computer.
3. **Disc vorbereiten**: Das Telefon analysiert die Videos und zeigt dann die Bildrate der Disc und ihre
   höchstmögliche Größe. Fehlt dem Telefon Platz, sagt es das.
4. Ändern Sie **Name der Disc** und **Texte der Menüs** (jede Schaltfläche und jeden Text).
5. **Disc kompilieren**. Der **Entwurfsmodus** erstellt eine schnelle, nicht konforme Disc, nur zum
   Ausprobieren; lassen Sie ihn für eine Disc zum Brennen ausgeschaltet.

Die Kompilierung läuft bei ausgeschaltetem Bildschirm weiter und während Sie andere Apps verwenden; eine
Benachrichtigung zeigt ihren Fortschritt. Sie dauert etwa so lange wie die Videos, oft länger: Lassen Sie
das Telefon am Ladegerät. Am Ende prüft das Telefon die Disc mit denselben Prüfungen wie **Disc
diagnostizieren** auf einem Computer, und das ISO-Abbild liegt im Ordner `Download/BDStyler` des Telefons.

Zum Brennen: Kopieren Sie das Abbild auf einen Computer (mit einem USB-Kabel, einer Speicherkarte oder
einem Cloud-Ordner) und wählen Sie dann in BDStyler auf dem Computer **Datei › ISO-Abbild brennen** (siehe
[Brennen](10-burning.md)).

## Ein Projekt bearbeiten

Der Teil **Projekte** öffnet dieselben `.bdstyler`-Projekte wie der Computer oder legt neue an:

* **Projekt öffnen…** öffnet ein auf das Telefon kopiertes Projekt; **Neues Projekt…** legt eines aus
  einer Vorlage an, aus [einer eigenen](#eigene-vorlagen) oder einer von BDStyler; **Fortsetzen** holt
  Änderungen zurück, die nicht gespeichert wurden.
* Drei Registerkarten: **Menüs**, **Titel** und **Disc**.
  * **Menüs**: Tippen Sie ein Element an, um es auszuwählen (halten Sie es gedrückt, um
    [mehrere auszuwählen](#mehrere-elemente-auswählen-kopieren-und-einfügen)), ziehen Sie die Auswahl, um sie
    zu verschieben, ziehen Sie die Ecke eines einzelnen Elements, um seine Größe zu ändern. Fügen Sie Texte,
    Bilder, Formen und Schaltflächen hinzu;
    legen Sie ihre Farben, die Aktionen der Schaltflächen und ihre Navigation fest; den Hintergrund und
    die Musik des Menüs; fügen Sie Menüs hinzu, duplizieren oder löschen Sie sie und wählen Sie das
    Hauptmenü. Seit 2.11.0 gehören zu den Aktionen **Titel nacheinander abspielen**
    ([wie](07-buttons.md#titel-nacheinander-abspielen)), **Wiedergabe fortsetzen**
    ([experimentell](07-buttons.md#die-fortsetzen-schaltfläche-experimentell)) und die Wahl eines Tons oder von
    Untertiteln **nach ihrer Sprache** ([wie](07-buttons.md#nach-sprache-auswählen)).
    Seit 2.8.0 kann hinter einem Menü ein Video laufen (experimentell, noch nie auf einem Player
    ausprobiert): Wählen Sie **Video in Schleife** bei **Hintergrund**, dann unter **Video** eine Datei des
    Telefons; **Skalierung** passt es an. Das Telefon misst das Video und lehnt eine Datei ab, die es nicht
    lesen kann ([Ein Video hinter einem Menü](06-menus.md#ein-video-hinter-einem-menü)). Ein Menü mit Musik oder
    mit einem Video hat **Menüdauer (s, 0 = automatisch)**, und seine Musik hat **Einblenden (s)** und
    **Ausblenden (s)**, in ganzen Sekunden ([Die Dauer eines Menüs](06-menus.md#die-dauer-eines-menüs)). Seit 2.13.0 legt **Am Ende seiner Dauer** fest, was nach einem Menü geschieht (experimentell: [Was nach einem Menü geschieht](06-menus.md#was-nach-einem-menü-geschieht)). Eine
    Schaltfläche, die ein Video zeigt, hat eine Auswahl **Beschriftung**: **In der Schaltfläche**,
    **Unter dem Bild**, **Rechts vom Bild**, **Links vom Bild** oder **Über dem Bild**
    ([Text getrennt vom Bild](07-buttons.md#text-getrennt-vom-bild)). Wenn Sie am Feld mit dem Text ziehen,
    bewegt sich die ganze Schaltfläche; den Text allein kann man auf dem Telefon nicht verschieben, und
    **Von Hand platziert** besagt, dass er auf einem Computer über das Bild gelegt wurde.
    Eine Schaltfläche kann ein Bild zeigen ([Schaltflächen](07-buttons.md#bilder-auf-einer-schaltfläche)):
    in ihrem **Aussehen** **Bild der drei Zustände** mit seiner **Skalierung** und **Bild dieses
    Zustands** für den darüber gewählten Zustand; **Auswählen…** nimmt ein Bild vom Telefon, und
    **Entfernen** nimmt es weg. Ein fehlendes Bild wird unter seinem Namen gesagt, und **Dieses Aussehen
    auf die Schaltflächen des Menüs übertragen** nimmt die Bilder mit den Farben mit. Ein Bild, das fehlt
    oder nicht gelesen werden kann, lässt für diese Schaltfläche das einfache Rechteck übrig, im Editor und
    auf der Disc, wie auf einem Computer; eine Disc, deren Bild da ist, das die Anwendung aber nicht
    zeichnen kann, weil ffmpeg fehlt, wird nicht erstellt, wie bei jedem anderen Bild eines Menüs.
    Auch die Effekte eines Textes, eines Bildes und einer Form werden hier eingestellt, mit
    denselben Feldern und denselben Grenzen wie auf einem Computer: **Kontur**, **Schatten**,
    **Deckkraft**, **Drehung** und **Farbverlauf** (siehe [Menüs](06-menus.md#texte)), ebenso **Kontur** und
    **Schatten** der [Beschriftung einer Schaltfläche](07-buttons.md#kontur-und-schatten-der-beschriftung),
    unter ihrer Schriftart. Das Menü wird mit ihnen gezeichnet. Die Schaltflächen **−** und **+** eines Winkels laufen im Kreis: von 345 auf 0 und
    von 0 zurück auf 345. Die beiden Versätze eines Schattens können negativ sein: Ihre Felder öffnen
    deshalb die Buchstabentastatur, auf der das Minuszeichen bei den Symbolen steht (die Zifferntastatur
    mancher Telefone hat keines); auch die Schaltfläche **−** geht unter null. **X** und **Y** öffnen die
    Buchstabentastatur ebenfalls, solange das Element vor dem Menü beginnt, was eine um eine
    Vierteldrehung gedrehte Form tun kann. Die Felder unter **Position und Größe** nehmen an, was sie
    anzeigen, auch jenseits des Menüs: Ein Element, das über dem Menü beginnt oder höher ist als dieses,
    behält seine Zahl, und **+** und **−** ändern sie von dort aus: Nach einem Schritt des einen bringt
    der andere sie zurück, außer wenn dieser Schritt an einem Ende verkürzt wurde (bei 0, bei 1 für eine
    Größe oder am rechten oder unteren Rand des Menüs): Der andere macht dann einen ganzen Schritt, und
    die Zahl ist nicht dieselbe wie vorher. Eine Schaltfläche kann ohne Wirkung bleiben oder weniger als
    einen Schritt bewirken, wenn das Element den rechten oder unteren Rand des Menüs erreicht, wenige
    Pixel davor endet, über ihn hinausgeht oder länger ist als das Menü, und nachdem das Element anders
    als durch dieses Feld geändert wurde, etwa durch Ziehen. Wenn Sie die Zahl antippen oder eine Änderung
    rückgängig machen, werden diese Grenzen neu bestimmt: von der Stelle aus, an der das Element dann
    steht.
  * **Titel**: Fügen Sie Videos oder [einen leeren Platzhalter](05-videos-and-titles.md#einen-leeren-platzhalter-hinzufügen)
    hinzu, der auf ein Video wartet (**Leeren Platzhalter hinzufügen**); wählen Sie das Video eines Titels oder
    lassen Sie es neu einlesen
    (**Erneut analysieren**: Ihre Spuren und deren Einstellungen bleiben erhalten, während die Wahl eines Videos
    sie neu anlegt; Versionen der App bis 2.10.5 haben die Schaltfläche nicht), legen Sie seine Kapitel fest (auch
    automatische Kapitel, die des Videos oder die einer [Kapiteldatei](05-videos-and-titles.md#kapiteldateien)),
    die Seiten seines Kapitelmenüs (**Kapitelmenü erzeugen**, danach
    **Kapitelmenü aktualisieren**, wenn sich die Kapitel ändern: Seiten mit 3 Spalten und 2 Zeilen, **Zurück**
    zum Hauptmenü, das Aussehen des Hauptmenüs, kein Bild des Videos; siehe
    [Menüs](06-menus.md#menüs-verwalten), die Seiten wurden noch auf keinem Player ausprobiert, und nichts führt
    zur ersten, bis Sie eine Schaltfläche **Zu einem Menü wechseln** dorthin hinzufügen), seine Tonspuren und
    Untertitel und was an seinem Ende geschieht. Sein Pop-up-Menü steht
    [weiter unten](#das-pop-up-menü-eines-titels).
    Unter jeder Untertitelspur, die aus einem Text gezeichnet wird (eine Untertiteldatei, eine
    Textspur des Videos), geben **Buchstabenfarbe** und **Buchstabengröße** ihr ein eigenes Aussehen statt
    dem der Disc (seit 1.5.0); eine kopierte Bildspur behält ihre Bilder, und ein Hinweis sagt das.
    **Verschiebung (ms)** verschiebt die ganze Spur zeitlich, für jede Spur, die auf die Disc kommt, auch
    eine kopierte: Eine positive Zahl verzögert sie, eine negative zieht sie vor. Das Feld öffnet die
    Buchstabentastatur, auf der das Minuszeichen bei den Symbolen steht, und die Tasten **−** und **+**
    ändern den Wert um 100 ms (eine negative Zahl, die auf dem Computer eingegeben wurde, wird angezeigt und behalten).
    **Erzwungene Untertitel (experimentell)** markiert die Spur als erzwungen, für eine Spur, die BDStyler
    zeichnet oder umwandelt (eine kopierte PGS-Spur behält ihre eigenen Kennzeichen, und der Schalter ist
    für sie aus); kein Player wurde damit ausprobiert, und was ein Player mit einer erzwungenen Spur
    macht, während die Untertitel aus sind, ist nicht bekannt. **Stile der Datei behalten (experimentell)**
    ist für eine Spur aus einer ASS- oder SSA-Datei oder einem solchen Stream: Sie wird in den Farben und an
    den Stellen gezeichnet, die ihr Skript sagt, statt im Aussehen der Disc (für jede andere Spur ist der
    Schalter aus); kein Player wurde damit ausprobiert (siehe
    [Videos und Titel](05-videos-and-titles.md#untertitel)). Unter jeder Tonspur wählt **Ton auf der Disc**
    wie auf dem Computer zwischen **Bei Bedarf in AC-3 umgewandelt** und **Originalton (experimentell)** und
    sagt, was die Spur auf der Disc wird (siehe
    [Videos und Titel](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original)).
    Eine am Computer erstellte [Foto-Diashow](05-videos-and-titles.md#foto-diashows-experimentell)
    (experimentell) zeigt die Zahl ihrer Fotos: Sie können ihre Kapitel umbenennen oder mit **Durch ein Video
    ersetzen…** ein Video an ihre Stelle setzen, aber keine erstellen und weder ihre Fotos noch deren Dauern
    oder ihre Musik ändern.
  * **Disc**: der Name des Projekts, die **Datenträgerbezeichnung** (der Name der Disc), der Disc-Typ (seit
    2.6.0 auch DVD-5 und DVD-9: [AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell),
    experimentell), die Videoqualität, das **Videoformat** (1080 oder 720p, experimentell: teilweise auf einem
    Player abgespielt, nur mit 50 Bildern pro Sekunde; seine Wahl wandelt die Menüs um und verschiebt die
    Bildrate, wie auf dem Computer), die
    Bildrate (die Liste ist die des Formats), Größe, Farbe, Kontur und Rand der Untertitel und der Kasten
    hinter ihnen (seit 1.5.0, die letzten drei; der Kasten ist experimentell und hat seinen Hinweis unter
    seiner Zeile; auf dem Telefon gibt es keine Vorschau), die **AC-3-Bitrate** (die
    Rate des Tons, der in AC-3 umgewandelt wird: [Die Disc erstellen](09-making-the-disc.md#kodierung)),
    **Lautstärke normalisieren** (seit 1.3.0: Jeder Ton, der kodiert wird, wird auf -23 LUFS gebracht,
    standardmäßig aus, mit einem Hinweis unter den Einstellungen, der sagt, was es tut), **Beim Start der
    Disc**, die Farben des Projekts und **Prüfen**, das die Probleme auflistet. Die auf einem Computer gewählte
    Schrift der Untertitel wird behalten und gespeichert, und ein Hinweis zeigt sie, aber sie lässt sich hier
    nicht ändern: Das Telefon zeichnet die Untertitel mit Liberation Sans, und **Prüfen** sagt das, wenn das
    Projekt eine andere Schrift nennt.
* **Rückgängig** und **Wiederholen**, **Speichern** und **Speichern unter…**.

Wenn Sie ein Projekt auf dem Telefon kompilieren, wird es mit den Einstellungen kompiliert, die es enthält,
**Lautstärke normalisieren** eingeschlossen: Das Telefon misst dann jeden Ton mit seinem eigenen ffmpeg,
und eine AC-3-Spur, die kopiert würde, wird erneut kodiert, was **Ton auf der Disc** sagt. Der Pegel wurde
per Softwaremessung auf einem Computer geprüft (siehe
[Die Disc erstellen](09-making-the-disc.md#kodierung)); **die Messung wurde noch nicht auf einem Telefon
ausprobiert**, und das Kompilieren dauert damit länger.

Ein auf dem Telefon gespeichertes Projekt behält die Pfade, die der Computer verwendet. Liegt ein Video
oder ein Bild des Projekts nicht auf dem Telefon, listet die App es unter **Fehlende Dateien** auf: Kopieren
Sie sie auf das Telefon, dann **Auf diesem Telefon suchen**; sie werden anhand ihrer Namen gefunden.

Was das Telefon nicht kann: Elemente gruppieren oder die Gruppierung aufheben (eine am Computer erstellte
Gruppe wird als Ganzes ausgewählt und verschoben), eine Diashow erstellen oder ändern, ein DVDStyler-Projekt
importieren und brennen. Eine Form, die um einen anderen Winkel als eine Vierteldrehung gedreht ist, wird
gedreht gezeichnet, aber der Rahmen um sie, den Sie ziehen und in der Größe ändern, ist der ihres Kastens,
bevor sie gedreht wird.

### Mehrere Elemente auswählen, kopieren und einfügen

Seit 2.11.0.

* **Tippen** Sie ein Element an, um es auszuwählen; eine am Computer erstellte Gruppe wird als Ganzes
  ausgewählt, und ein zweites Antippen behält nur dieses Element. **Halten Sie ein Element gedrückt**, um es
  zur Auswahl hinzuzufügen oder daraus zu entfernen. Tippen Sie auf eine freie Stelle, um nichts auszuwählen.
  In der Liste der Elemente unter dem Menü (auf einem Tablet in den Ebenen des Seitenbereichs) wählt ein
  Antippen ein Element allein aus, und ein langes Drücken fügt es zur Auswahl hinzu oder entfernt es daraus.
* Ziehen Sie die Auswahl, um sie als Ganzes zu verschieben; gesperrte Elemente bleiben, wo sie sind.
* Über dem Menü wirken Schaltflächen auf die Auswahl: **Duplizieren**, **Löschen**, **Anordnung**,
  **Ausrichten**, **Verteilen** (ab drei Elementen), **Kopieren** und **Ausschneiden**; sobald etwas kopiert
  wurde, **Einfügen**. Mehrere Elemente werden an dem Kasten ausgerichtet, der sie alle umschließt, ein
  einzelnes Element am Menü. Auf einem Tablet stehen Kopieren, Ausschneiden, Einfügen, Ausrichten, Verteilen
  und die Reihenfolge in der Werkzeugleiste, und auch eine Tastatur funktioniert: **Strg+C**, **Strg+X**,
  **Strg+V**, **Strg+A** (alles markieren), **Strg+D** (duplizieren), **Entf**, **Esc** und die Pfeiltasten,
  um die Auswahl zu verschieben (mit **Umschalt** um je 10 Pixel).
* Was Sie kopieren, lässt sich in ein anderes Menü oder ein anderes Projekt einfügen, solange die App geöffnet
  bleibt. Es ist die eigene Zwischenablage von BDStyler, nicht die des Telefons: Sie geht verloren, wenn
  Android die App schließt, und nichts gelangt vom Telefon auf den Computer. Das Eingefügte behält seine
  Stelle oder rückt etwas zur Seite, wenn es ein Element genau verdecken würde. Zusammen eingefügte
  Schaltflächen behalten die Pfeiltasten zwischen sich.

### Die Disc am Bildschirm ausprobieren

Seit 2.11.0 spielt **▶ Simulieren** (über dem Menü; auf einem Tablet **Simulieren** in der Werkzeugleiste oder
**F5** auf einer Tastatur) die Disc auf dem Bildschirm ab, wie [auf einem Computer](08-trying-the-disc.md).
Währenddessen lässt sich nichts ändern; **Zurück zur Bearbeitung** oder die Zurück-Geste führt zum Editor
zurück, auf das zuletzt gesehene Menü.

* Die Simulation beginnt mit dem gezeigten Menü (bei einem Pop-up-Menü mit laufendem Film und geöffnetem
  Menü). Sie spielt nicht ab, was die Disc zuerst abspielt.
* Tippen Sie eine Schaltfläche des Menüs an, um sie zu betätigen, oder verwenden Sie die auf dem Bildschirm
  gezeichnete Fernbedienung: **Top Menu**, **Pop-up-Menü**, die Pfeiltasten und **OK**,
  **Vorheriges Kapitel**, **Nächstes Kapitel** und **Ende des Titels** (in einem Menü mit einem Ende **Ende der Menüdauer**). Auch eine Tastatur funktioniert (die
  Pfeiltasten, die **Eingabetaste**, **Pos1** für Top Menu, **Bild auf**, **Bild ab**, **Ende** und **P**),
  ebenso die Pfeiltasten und **OK** einer Fernbedienung.
* Die Videos werden nicht gezeigt: Ein dunkler Bildschirm nennt den Titel, das Kapitel und die Spuren, über
  einer Leiste der Kapitel.
* Lässt sich die Disc noch nicht erstellen, sagt eine Meldung, warum, und nur die Menüs werden ausprobiert:
  Die Pfeiltasten und die Schaltflächen, die zu einem Menü führen, funktionieren, die Videos starten nicht.

### Eigene Vorlagen

Seit 2.11.0 erstellt und bewahrt das Telefon eigene Vorlagen, wie der Computer.

* Im Editor **⋮ › Als Vorlage speichern…** (auf einem Tablet **Datei › Als Vorlage speichern…**): Füllen Sie
  das Feld **Name** aus (und wenn Sie möchten **Beschreibung**), dann **Vorlage speichern**. Die Menüs
  bleiben erhalten, mit ihren Bildern und ihrer Musik; die Videos, Untertitel, Kapitel und Pop-up-Menüs nicht:
  Jeder Titel wird zu einem Platzhalter, den Sie füllen.
* **Neues Projekt…** listet sie unter **Meine Vorlagen**. Das **⋮** einer Vorlage bietet **Exportieren…**
  (eine `.bdtemplate`-Datei, dieselbe wie auf einem Computer), **Umbenennen…** und **Löschen**.
  **Vorlage importieren…** fügt eine hinzu, die Ihnen jemand gegeben hat oder die Sie auf Ihrem Computer
  exportiert haben. Der Teil **Disc aus Videos** bietet nur die Vorlagen von BDStyler an.
* Die Vorlagen werden in der App aufbewahrt: Sie zu deinstallieren oder ihre Daten zu löschen, löscht sie.
  Exportieren Sie die, die Sie behalten möchten. Ein Projekt aus einer eigenen Vorlage bekommt eine Kopie
  ihrer Dateien, in `Download/BDStyler/Media/Templates`.

> [!WARNING]
> Die Auswahl mehrerer Elemente, Kopieren und Einfügen, die Simulation und eigene Vorlagen wurden noch nicht
> auf einem Telefon oder einem Tablet ausprobiert. Bewahren Sie eine Kopie eines Projekts auf, bevor Sie es
> ändern.

### Das Pop-up-Menü eines Titels

Ein Titel kann ein **Pop-up-Menü** haben (seit 2.4.0, experimentell): das Menü, das die **Pop-up**-Taste der
Fernbedienung über dem laufenden Film öffnet ([Videos und Titel](05-videos-and-titles.md#pop-up-menü)). Das
Telefon macht dasselbe wie der Computer.

* Auf der Registerkarte **Titel**, unter den Untertiteln des Titels, macht **Pop-up-Menü erstellen** aus den
  Spuren und den Kapiteln des Titels und aus den anderen Videos ein fertiges Menü und öffnet es auf der Registerkarte **Menüs**.
  **Pop-up-Menü bearbeiten** öffnet das, das der Titel schon hat.
* **Pop-up-Menü neu erstellen** setzt ein neues fertiges Menü an seine Stelle. Das ist selten nötig: Solange
  Sie im Menü nur die Farben sowie Kontur und Schatten der Beschriftungen geändert haben, folgt es dem Titel
  von selbst, wie am Computer. Alles, was Sie daran geändert haben, auch Farben, Kontur und Schatten, geht beim
  Neuerstellen verloren. **Pop-up-Menü entfernen** nimmt es weg. Beide fragen nicht nach: **Rückgängig** holt
  das Menü zurück.
* Auf der Registerkarte **Menüs** steht es in der Liste der Menüs nach den anderen, als **Pop-up-Menü von
  „Film“**. Es wird bearbeitet wie sie, über einem Bild des Films oder einem dunklen Grau, wenn das Telefon
  keines zu zeigen hat; gebrannt wird das nie. Es bekommt keinen Namen, keinen Hintergrund und keine Musik. Es
  lässt sich weder duplizieren noch als Hauptmenü festlegen, und keine Schaltfläche kann zu ihm führen.
* **Jede Schaltfläche schließt es.** Eine ohne Aktion tut nur das und sagt **Menü schließen**. **Aktion
  hinzufügen** beginnt mit einem Kapitel desselben Titels. Die Nummer einer Spur oder eines Kapitels tippen
  Sie ein, wie bei jeder Schaltfläche auf dem Telefon: Die Listen, die der Computer für dieses Menü hat, gibt
  es hier nicht.
* Um das Menü vor dem Brennen über dem Film zu sehen, drücken Sie in diesem Menü
  [**▶ Simulieren**](#die-disc-am-bildschirm-ausprobieren): Der Film erscheint als dunkler Bildschirm mit
  seinem Namen.

> [!WARNING]
> Nichts davon wurde bisher auf einem Telefon oder einem Tablet ausprobiert; erst ein Player hat ein
> Pop-up-Menü gezeigt, und zwar eines, das auf einem Computer erstellt wurde. Und ein Projekt, das diese
> Version von BDStyler gespeichert hat, mit oder ohne Pop-up-Menü, lässt sich mit Version 2.10 oder älter nicht
> mehr öffnen, weder auf einem Telefon noch auf einem Computer: Aktualisieren Sie BDStyler auf jedem davon.

## Auf einem Tablet

Auf einem großen Bildschirm zeigt der Editor **das Fenster von Version 2.0**, das des Computers:
dieselben Projekte, dieselben Änderungen, dieselben Discs. Entscheidend ist die Größe des Fensters,
nicht das Gerät: mindestens **840 dp breit und 480 dp hoch**. Ein Tablet im Querformat hat das. Ein
Telefon im Querformat ist meist niedriger als 480 dp, und ein Tablet im Hochformat oder im geteilten
Bildschirm meist schmaler als 840 dp: Sie behalten die drei Registerkarten oben, und der Bildschirm wechselt,
wenn die Fenstergröße sich ändert, mit dem Projekt, wie es war. Auf einem Tablet übernimmt die ganze
Anwendung (die Liste der Projekte, die der Videos, die Lizenzen) die Farben des Fensters.

* **Oben**: der Name des Projekts und ob es gespeichert ist, das Menü **Datei** (Speichern, Speichern
  unter, Als Vorlage speichern, Kompilieren, Schließen), Rückgängig, Wiederholen, Speichern und die
  **Befehlssuche** (mit der Tastatur: Alt+Q), die die wichtigsten Befehle des Fensters über ihren Namen findet
  (Datei, Bearbeiten, Hinzufügen, Anordnen, Menü und Ansicht, die Zoom und Darstellung enthält). Rechts in der
  Leiste blenden zwei Schaltflächen den Seitenbereich und den Inspektor ein oder aus.
* **Werkzeugleiste**: einen Text, ein Bild, eine Form oder eine Schaltfläche hinzufügen; Videos oder ein
  Menü hinzufügen; kopieren, ausschneiden und einfügen; die Auswahl ausrichten, verteilen und anordnen;
  **Simulieren**. Rechts zeigt die
  **Anzeige der Disc** in Blau, Bernstein oder Rot, wie groß die Disc im Verhältnis zum Platz ihres Typs
  werden darf; sie öffnet **Kompilieren** mit den Einstellungen, den Farben, den Problemen und der
  Kompilierung.
* **Links**: die **Menüs** als kleine Bilder (antippen zum Öffnen, lange antippen zum Duplizieren, Löschen,
  als Hauptmenü festlegen oder für die automatische Navigation), die **Titel und Videos** und die
  **Ebenen** des Menüs: die vorderste zuerst, jeweils mit einem Auge (ein- oder ausblenden) und einem
  Schloss (sperren), und ein Filter nach Art.
* **In der Mitte**: das Menü. Mit zwei Fingern zoomen, mit einem Finger auf dem grauen Hintergrund
  verschieben; die untere Leiste hat den Zoom (5 % bis 800 %), 100 % und **An das Fenster anpassen**.
* **Rechts**: der **Inspektor**: **Eigenschaften**, **Titel**, **Navigation** und **Stil** dessen, was
  ausgewählt ist (das Element, sonst das Menü, oder der im Seitenbereich gewählte Titel). Die Effekte
  eines Elements ([Menüs](06-menus.md#texte)) stehen auf seiner Registerkarte **Stil**: **Kontur** und
  **Schatten** eines Textes oder der Beschriftung einer Schaltfläche, **Deckkraft** eines Bildes, **Farbverlauf** und **Schatten** einer Form; die
  **Drehung** einer Form steht im Abschnitt **Form** der Registerkarte **Eigenschaften**. Sind mehrere
  Elemente ausgewählt, sagt er, wie viele, mit Schaltflächen zum Duplizieren oder Löschen; **Navigation** und
  **Stil** gelten nur für ein einzelnes Element.
* **Das Pop-up-Menü eines Titels** ([weiter oben](#das-pop-up-menü-eines-titels)): Die Befehle, die es
  erstellen, öffnen, neu erstellen und entfernen, stehen auf der Registerkarte **Titel** des Inspektors, die
  für das gezeigte Menü auch auf seiner Registerkarte **Eigenschaften**. Die Statusleiste sagt dann
  **Pop-up-Menü von „Film“**, und die Zeile dieses Titels ist im Seitenbereich markiert, dessen kleine Bilder
  die der anderen Menüs sind.
* **Dunkel oder hell**: **Ansicht** in der Statusleiste bietet **Wie das System** (Standard),
  **Dunkel** oder **Hell**.

Das Fenster macht dieselben Änderungen wie der Editor des Telefons. Noch nicht dabei, verglichen mit
dem Computer, unter anderem: das Raster und die Sicherheitsbereiche, die Lineale und Hilfslinien, das
Gruppieren von Elementen, das Brennen und eine andere Akzentfarbe als Blau. Die Videos, die Sie für ein
Menü oder einen Titel wählen, öffnen weiterhin die Liste des Telefons im Vollbild.

Wie auf dem Telefon wird eine Form, die um einen anderen Winkel als eine Vierteldrehung gedreht ist,
gedreht gezeichnet, aber der Rahmen um sie, den Sie ziehen und in der Größe ändern, ist der ihres
Kastens, bevor sie gedreht wird.

> [!WARNING]
> Ein Tablet hat dieses Fenster einmal gezeigt, in der dritten Beta von 2.0 (es öffnete sich mit einem neuen
> Projekt), aber es wurde nicht gemeldet, dass darauf ein ganzes Projekt bearbeitet wurde, und diese Version
> wurde nur kompiliert und geprüft. Bewahren Sie eine Kopie eines Projekts auf, bevor Sie darüber speichern,
> und melden Sie, was falsch aussieht oder nicht funktioniert.

## Die Testdisc

**Testdisc kompilieren** erstellt einen 4 Sekunden langen Film mit Untertiteln und einem Menü,
kompiliert und prüft ihn: eine schnelle Möglichkeit, zu prüfen, ob BDStyler auf Ihrem Telefon
funktioniert.

## Lizenzen

Der Bildschirm **Lizenzen** zeigt die Lizenz jedes Bestandteils, den die App enthält, ffmpeg
eingeschlossen.

Weiter: [Glossar und Fragen](13-glossary-and-faq.md).
