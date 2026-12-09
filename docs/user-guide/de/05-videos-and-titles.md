# 5. Videos und Titel

Jedes Video der Disc ist ein **Titel**. Dieses Kapitel zeigt, wie Sie Videos hinzufügen und einstellen,
was der Zuschauer in jedem findet: Kapitel, Tonspuren und Untertitel.

## Videos hinzufügen

* **Start › Videos hinzufügen** (auch auf den Registerkarten **Einfügen** und **Titel**), dann eine oder
  mehrere Dateien wählen.
* Oder ziehen Sie die Dateien aus Ihrem Dateimanager und legen Sie sie im Fenster ab.

BDStyler nimmt die üblichen Videodateien an: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv` und jede andere Datei, die ffmpeg liest (wählen Sie **Alle Dateien** im Öffnen-Fenster).

Stammt das Projekt aus einer Vorlage, füllen die Videos zuerst ihre **Platzhalter** (die Titel, die auf
ein Video warten), in der natürlichen Reihenfolge ihrer Dateinamen: `Folge 2` kommt vor `Folge 10`.
Benennen Sie Ihre Dateien in der gewünschten Reihenfolge, oder füllen Sie die Platzhalter einzeln.
Überzählige Videos werden zu neuen Titeln am Ende der Liste.

### Ein Video zuweisen oder ersetzen

* Doppelklicken Sie im linken Bereich auf einen Platzhalter, oder wählen Sie einen Titel aus und klicken
  Sie auf **Titel › Video auswählen**.
* Bei einem Titel, der schon ein Video hat, ersetzt derselbe Befehl es. Der Titel behält seinen Namen, was
  auf ihn folgt, und die Schaltflächen, die zu ihm führen.

### Entfernen, was Sie nicht brauchen

* **Titel › Leere Platzhalter entfernen** entfernt jeden Titel, der noch kein Video hat, und die
  Schaltflächen, die zu ihm führten. Was danach kam, wird neu verbunden: In einer Serie mit sechs Folgen,
  von denen Sie vier gefüllt haben, kehrt Folge 4 dann zum Menü zurück, statt zu einer leeren Folge 5
  weiterzuspringen.
* **Titel › Löschen** löscht den ausgewählten Titel. Die Schaltflächen, die zu ihm führten, bleiben ohne
  Ziel: Ihre Aktion lautet im Bereich **Eigenschaften** **Einen Titel abspielen (nicht gefunden)**, und
  auf der Disc würden sie nichts tun. Geben Sie ihnen eine andere Aktion oder löschen Sie sie ebenfalls.

## Die Analyse eines Videos

Wird ein Video hinzugefügt, liest BDStyler es mit ffprobe: seine Länge, sein Bild, seine Tonspuren, seine
Untertitel und seine Kapitel. Der Titel zeigt dann im linken Bereich eines dieser Symbole:

* **○ Video noch auszuwählen**: ein Platzhalter einer Vorlage, noch ohne Video.
* **✓ konform**: Bild und Ton folgen schon den Blu-ray-Regeln.
* **↻ zu konvertieren**: Das Video wird beim Erstellen der Disc umgewandelt. Das ist bei fast jedem Video
  normal: Telefone, Kameras und das Internet verwenden andere Formate als Blu-ray.
* **✗ keine Videospur**: Die Datei enthält kein Bild, etwa eine Tondatei.
* **? nicht analysiert**: ffprobe konnte die Datei nicht lesen, oder ffmpeg wurde nicht gefunden. Der
  Titel wird trotzdem hinzugefügt, und die Statusleiste sagt, was schiefging.

Fahren Sie mit der Maus über den Titel, um Einzelheiten zu lesen, oder verwenden Sie **Titel ›
Analysebericht** für den vollständigen Bericht über jede Spur. **Titel › Erneut analysieren** liest die
Datei noch einmal, nachdem Sie sie ersetzt oder ffmpeg repariert haben.

## Der Bereich Titel

Wählen Sie im linken Bereich einen Titel aus: Der rechte Bereich zeigt alles, was ihn betrifft. Jede
Änderung lässt sich mit **Strg+Z** rückgängig machen.

![Der Bereich Titel: Name, Datei und ihre Analyse, was am Ende geschieht, die Kapitel sowie die Ton- und Untertitelspuren](../../images/title-panel.png)

### Name, Datei und Analyse

* **Name**: der Name des Titels in BDStyler (im linken Bereich, in den Aktionen der Schaltflächen). Der
  Zuschauer sieht ihn nie: Auf dem Bildschirm erscheint der Text der Schaltflächen.
* **Datei**: das Video, mit **Video auswählen…** (oder **Video ersetzen…**).
* **Analyse**: das Ergebnis der Analyse, mit **Erneut analysieren** und **Bericht…**.

### Abspielen

* **Am Ende**: was der Player tut, wenn der Titel endet:
  * **Zurück zum Hauptmenü** (die übliche Wahl);
  * **Menü „…“**: ein anderes Menü, etwa das Kapitelmenü oder das der Extras;
  * **„…“ abspielen**: ein anderer Titel, um Folgen oder die Momente einer Hochzeit aneinanderzureihen;
  * **Wiedergabe beenden**.
* **Video**: wie das Bild verarbeitet wird.
  * **Automatisch (bei Bedarf konvertieren)**: Das Video wird ins Blu-ray-Format umgewandelt. Behalten
    Sie diese Wahl.
  * **Immer neu kodieren**: heute dasselbe wie **Automatisch**: Das Bild wird immer umgewandelt.
  * **Ohne Neukodierung kopieren (experimentell)**: Ein Video, das schon im Blu-ray-Format vorliegt
    (H.264, 1920 × 1080, 23,976 Bilder pro Sekunde), wird unverändert kopiert, ohne jeden Verlust und
    viel schneller. BDStyler prüft es Bild für Bild; passt es nicht, wird es trotzdem umgewandelt, mit
    einer Warnung. Bisher hat erst ein einziger Player ein kopiertes Video abgespielt: Probieren Sie
    eine solche Disc auf Ihrem aus.

### Kapitel

Die Liste der Kapitel, jedes mit seinem Startzeitpunkt und einem optionalen Namen. Zeitpunkte schreibt
man `Stunden:Minuten:Sekunden.Millisekunden`, etwa `00:05:30.000` für fünfeinhalb Minuten.

* Klicken Sie auf einen Zeitpunkt oder einen Namen, um ihn zu ändern.
* Geben Sie im Feld unter der Liste einen Zeitpunkt ein und klicken Sie auf **Hinzufügen**; bei leerem
  Feld setzt **Hinzufügen** ein Kapitel nach dem letzten.
* **Löschen** löscht das ausgewählte Kapitel.
* **Kapitel erstellen** ersetzt alle Kapitel durch eines alle N Minuten (wählen Sie N bei **Alle**).
* **Kapitel der Datei übernehmen** setzt die Kapitel wieder ein, die die Videodatei enthält, falls sie
  welche hat.

Zwei Kapitel können nicht zum selben Zeitpunkt beginnen, und keines nach dem Ende des Videos: BDStyler
lehnt das ab und sagt, warum. Lassen Sie das erste Kapitel bei `00:00:00.000` beginnen, am Anfang des
Videos, wie Player es erwarten.

> [!NOTE]
> Eine Vorlage, deren Menü Kapitelschaltflächen hat, braucht ebenso viele Kapitel. Geben Sie ihr ein
> Video ohne Kapitel, verteilt BDStyler diese Zahl von Kapiteln gleichmäßig über das Video. Echte Kapitel
> eines Videos ersetzt es nie.

### Tonspuren

Ein Video kann mehrere Tonspuren tragen: Sprachen, einen Kommentar, eine Audiodeskription. Die Tabelle
listet sie alle:

* **Gebrannt**: Entfernen Sie das Häkchen, um eine Spur von der Disc fernzuhalten. Mindestens eine Spur
  bleibt.
* **Spur** und **Sprache**: Die Sprache ist ein Code aus drei Buchstaben: `ger` (Deutsch), `eng`
  (Englisch), `fre` (Französisch), `spa` (Spanisch), `ita` (Italienisch), `und` (unbestimmt) … Player
  zeigen sie in ihrem Tonmenü an. Korrigieren Sie sie, wenn die Datei `und` angibt.
* **Auf der Disc**: die Nummer, die die Spur auf der Disc hat, und was aus ihr wird: unverändert
  **kopiert** (eine Dolby-Digital-Spur, die den Regeln folgt) oder nach Dolby Digital (AC-3) **kodiert**,
  in 5.1 oder Stereo.
* Die Pfeile verschieben eine Spur nach oben oder unten: Die erste Spur spielt der Player standardmäßig,
  und die Nummern sind die, die Schaltflächen wie „Tonspur 2 wählen“ verwenden.

Ein Video ohne Ton erhält eine stumme Spur: Jeder Blu-ray-Titel braucht eine.

### Untertitel

Die Tabelle listet die Untertitel, die das Video enthält, und die Untertiteldateien, die Sie hinzufügen.

* **SRT hinzufügen…** fügt eine Untertiteldatei im SRT-Format hinzu, dem verbreitetsten. Ihre Sprache wird
  aus dem Namen erraten: `film.de.srt` ist Deutsch, `film.en.srt` Englisch. Prüfen Sie sie in der Spalte
  **Sprache**.
* **Entfernen** entfernt die ausgewählte SRT-Datei (Spuren aus dem Video selbst werden stattdessen
  abgewählt).
* **Gebrannt**, **Sprache**, **Auf der Disc** und die Pfeile funktionieren wie bei den Tonspuren. Eine
  Disc enthält höchstens 32 Untertitelspuren pro Titel.
* **Beim Start**: eine Spur, die schon zu Beginn des Titels angezeigt wird, etwa deutsche Untertitel zu
  einem englischen Film. Ohne sie startet der Titel ohne Untertitel, und der Zuschauer schaltet sie mit
  der Fernbedienung oder einer Menüschaltfläche ein.

Den Text der Untertitel zeichnet BDStyler als Bilder, die Form, die Blu-ray-Player brauchen. Ihre Größe
(klein, normal oder groß) und ihre Farbe (weiß oder gelb) wählen Sie für die ganze Disc im Fenster **Disc
kompilieren**. Kursiv und fett bleiben erhalten, und eine Zeile kann oben im Bild stehen.

Manche Untertitel können noch nicht auf die Disc: Bild-Untertitel von DVDs oder Fernsehaufnahmen und
Blu-ray-Untertitel für eine andere Bildgröße. Die Tabelle markiert sie mit **Nicht gebrannt**.

## Gut zu wissen

* **Bildgröße**: Jeder Titel ist in Full HD, 1920 × 1080. Ein kleineres Video wird vergrößert, ein
  größeres (4K) verkleinert, und ein Video, das nicht das Format 16:9 hat, erhält schwarze Balken, ohne
  verzerrt zu werden.
* **Bildrate**: Eine BDStyler-Disc läuft mit 23,976 Bildern pro Sekunde, der Bildrate des Kinos. Videos
  mit 25, 30, 50 oder 60 Bildern pro Sekunde (die meisten Telefone und Kameras) werden umgewandelt: Bilder
  werden wiederholt oder ausgelassen, was manche Bewegungen etwas ruckeln lassen kann. Die Prüfungen im
  Fenster **Disc kompilieren** melden das für jeden Titel. Das
  [Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc)
  (auf Englisch) erklärt, wie Sie eine Disc mit 25 oder 29,97 Bildern pro Sekunde erstellen.
* **Interlaced-Videos** (Zeilensprung: alte Camcorder, Fernsehaufnahmen): Sie werden umgewandelt, ohne
  den Zeilensprung zu entfernen: In Bewegungen können feine waagerechte Streifen erscheinen. Wandeln Sie
  sie zuerst in einem Schnittprogramm um (Deinterlacing).
* **Qualität**: Die Umwandlung erhält die Qualität des Videos so gut wie möglich; hinzufügen kann sie
  keine.

Weiter: [Menüs](06-menus.md).
