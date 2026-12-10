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
* **Erkennen** sucht im Video selbst nach Schwarzbildern, Stille oder Szenenwechseln und ersetzt alle
  Kapitel durch die gefundenen
  ([weiter unten](#kapitel-anhand-von-bild-und-ton-erkennen)).

Zwei Kapitel können nicht zum selben Zeitpunkt beginnen, und keines nach dem Ende des Videos: BDStyler
lehnt das ab und sagt, warum. Lassen Sie das erste Kapitel bei `00:00:00.000` beginnen, am Anfang des
Videos, wie Player es erwarten.

#### Kapitel im Bild setzen

Über der Liste zeigt der Bereich **das Bild des Videos** zu einem Zeitpunkt, damit Sie ein Kapitel dorthin
setzen können, wo eine Szene beginnt, statt ihre Zeit zu erraten.

* Ziehen Sie den Schieberegler unter dem Bild, oder klicken Sie ihn an und verwenden Sie die Tasten: **←**
  und **→** springen um ein Bild, **Umschalt + ←** und **Umschalt + →** um eine Sekunde, **Bild auf** und
  **Bild ab** um zehn Sekunden, **Strg + Bild auf** und **Strg + Bild ab** um eine Minute, **Pos1** und
  **Ende** zum ersten und zum letzten Bild. Die Schaltflächen **−10 s** und **+10 s** beiderseits des
  Schiebereglers tun dasselbe für zehn Sekunden, und **−1 s**, **‹**, **›** und **+1 s** darunter für
  eine Sekunde und ein Bild.
* Die Zeit zwischen den Schaltflächen ist der Zeitpunkt des angezeigten Bildes, in derselben Form wie in
  der Liste. Es ist immer die Zeit eines Bildes: Bei 23,976 Bildern pro Sekunde beginnt kein Bild bei
  `00:00:20.000`; wer dorthin springt, sieht das Bild von `00:00:20.020`. **Hinzufügen** mit einem im Feld
  eingegebenen Zeitpunkt fügt weiterhin genau die eingegebene Zeit hinzu.
* Eine Markierung auf dem Schieberegler zeigt jedes Kapitel; das ausgewählte Kapitel hat eine kräftigere.
* **Hier hinzufügen** fügt ein Kapitel zum angezeigten Zeitpunkt hinzu, und **Hierhin verschieben**
  verschiebt das ausgewählte Kapitel dorthin. Beides ist ein Schritt für **Strg+Z**. Die üblichen
  Ablehnungen gelten: Ein Kapitel kann nicht dort hinzugefügt werden, wo schon eines beginnt.
* Wenn Sie ein Kapitel in der Liste auswählen, sehen Sie sein Bild; ebenso, wenn Sie das schon
  ausgewählte Kapitel erneut anklicken, um nach einem Blick woandershin zu ihm zurückzukehren. Auch das
  Eingeben eines Zeitpunkts im Feld unter der Liste oder das Ändern einer Zeit in der Liste zeigt das
  Bild.

Das Bild stammt aus **Ihrer Videodatei**. Wenn die Disc erstellt wird, beginnt der Encoder ein Kapitel mit
einem Schlüsselbild beim ersten Bild zu oder nach seiner Zeit; eine Änderung der Bildrate kann dieses Bild
um eines verschieben. Bei einem Video, das **ohne Neukodierung kopiert** wird, rückt jedes Kapitel auf das
nächste Schlüsselbild des Videos selbst, das ein anderes Bild sein kann als das angezeigte (fallen zwei
Kapitel auf dasselbe Schlüsselbild, kodiert BDStyler das Video, statt es zu kopieren); ein Hinweis unter
dem Bild sagt das.

Wo kein Bild gezeigt werden kann, tritt eine Meldung an seine Stelle und nennt den Grund: Der Titel ist
der Platzhalter einer Vorlage, der noch auf sein Video wartet, das Video wurde noch nicht analysiert, die
Datei wird nicht gefunden, oder ffmpeg konnte kein Bild lesen. Die Kapitel lassen sich weiterhin wie
bisher eintippen.

> [!NOTE]
> Eine Vorlage, deren Menü Kapitelschaltflächen hat, braucht ebenso viele Kapitel. Geben Sie ihr ein
> Video ohne Kapitel, verteilt BDStyler diese Zahl von Kapiteln gleichmäßig über das Video. Echte Kapitel
> eines Videos ersetzt es nie.

#### Kapitel anhand von Bild und Ton erkennen

**Erkennen** sucht im Video selbst nach den Stellen, an denen eine Sequenz endet, statt es in gleiche Teile
zu schneiden: das schwarze Bild einer Überblendung, die Stille zwischen zwei Sendungen, der Schnitt von
einer Szene zur nächsten. Es eignet sich für eine Fernsehaufzeichnung, in der die Werbeunterbrechungen
aus ein paar schwarzen Bildern und einem Moment der Stille bestehen, und für einen Film, der durch
Überblendungen in Sequenzen gegliedert ist. Es steht unter **Kapitel der Datei übernehmen**, mit drei
Einstellungen:

* **Methode**
  * **Schwarzbilder**: ein Kapitel dort, wo ein schwarzes Bild endet. Die Überblendungen zwischen
    Sequenzen und oft die Unterbrechungen einer Aufzeichnung.
  * **Stille**: ein Kapitel dort, wo eine Stille endet. Es hört auf die erste Tonspur des Titels, die auf
    die Disc kommt (in **Tonspuren** angehakt), die, die ein Player standardmäßig abspielt.
  * **Schwarz und Stille**: ein Kapitel nur dort, wo ein schwarzes Bild und eine Stille zusammentreffen, in
    dem Moment, in dem die erste von beiden aufhört. Es findet die wenigsten Stellen, und die, an denen
    eine Unterbrechung am wahrscheinlichsten ist: Eine Unterbrechung in einer Aufzeichnung ist meist
    schwarz und still zugleich. Eine, die nur schwarz oder nur still ist, wird übersehen.
  * **Szenenwechsel**: ein Kapitel bei jedem Schnitt des Bildes. Ein Film hat sehr viele davon, daher ist
    das die lauteste Methode: Die Kapitel sind beliebige Schnitte, keine Sequenzen, und der Mindestabstand
    sortiert aus.
* **Mindestabstand**: von 0,5 bis 240 Minuten, anfangs 2 Minuten. Von mehreren Stellen, die näher
  beieinander liegen als dieser Wert, behält BDStyler die erste. Auch das letzte Kapitel ist nie kürzer als der Abstand:
  Ein 10-Minuten-Video mit 2 Minuten Abstand erhält nach Minute 8 kein Kapitel mehr. Eine Erkennung macht
  nie mehr als 999 Kapitel: Darüber hinaus erhöht BDStyler den Abstand.
* **Empfindlichkeit**: **Niedrig**, **Normal** oder **Hoch**. Je höher sie ist, desto kürzer darf ein
  schwarzes Bild oder eine Stille sein, um zu zählen, und desto weniger dunkel oder leise muss es sein.
  **Normal** ist die Einstellung, mit der BDStyler geprüft wurde.

Klicken Sie auf **Erkennen**. Ein Fenster zeigt den Fortschritt, während BDStyler das ganze Video liest,
und **Abbrechen** hält es an: Nichts ändert sich. Es dauert. Bei zwei Stunden 1080p-Video sind es etwa 6
bis 7 Minuten, eine Hochrechnung aus einer Messung an zwei Minuten H.264 auf vier Prozessorkernen; ein
langsamerer Computer, ein 4K-Video oder HEVC brauchen länger. Eine Suche nach Stille liest nur den Ton und
ist viel schneller.

Am Ende **ersetzt** die neue Liste die alte in einem Schritt. Das erste Kapitel liegt bei `00:00:00.000`,
und die Kapitel heißen „Kapitel 1“, „Kapitel 2“ … Ein Kapitel liegt dort, wo das schwarze Bild oder die
Stille **endet**, denn die Sequenz beginnt, wenn es aufhört. Die Meldung unter der Tabelle nennt die Zahl,
zum Beispiel „3 Kapitel erkannt“ (das erste eingerechnet). **Strg+Z** bringt die vorherige Liste zurück,
mit den Namen, die Sie eingegeben hatten und die die neue Liste nicht behält. Bearbeiten Sie sie dann wie
jede Liste: **Hierhin verschieben** setzt ein Kapitel auf das richtige Bild, **Löschen** entfernt eines,
und die Namen lassen sich ändern.

* Führt eine Schaltfläche eines Menüs zu einem Kapitel, das die neue Liste nicht hat, ergänzt die Meldung
  „Schaltflächen führen zu Kapitel 12, das Video hat nur 3“. Die Prüfungen stoppen dann die
  Kompilierung, bis der Titel genug Kapitel hat oder die Schaltfläche woandershin führt.
* Wird nichts gefunden, sagt die Meldung „Keine Trennstelle gefunden: Die Kapitel sind unverändert.
  Versuchen Sie eine andere Methode, eine höhere Empfindlichkeit oder einen kürzeren Mindestabstand.“
* **Erkennen** braucht ein Video, das analysiert wurde und noch dort liegt, wo das Projekt es erwartet.
  Sonst ist die Schaltfläche ausgegraut und ihr Tooltip nennt den Grund (ein Platzhalter, der noch auf
  sein Video wartet, ein nicht analysiertes Video, eine Datei ohne Video); ist die Datei inzwischen
  verschwunden, sagt es die Meldung unter der Tabelle beim Klicken.
* **Stille** und **Schwarz und Stille** brauchen eine Tonspur in der Datei.
* Ein Video, das sich **in der Mitte ändert**, in der Größe seines Bildes oder im Aufbau seines Tons (zwei
  zusammengefügte Aufnahmen, ein Film in 5.1 und seine Werbung in Stereo), wird bis zum Ende gelesen: Was
  vor und nach der Änderung gefunden wird, bleibt erhalten, und ein schwarzes Bild oder eine Stille, die
  über sie hinweggeht, zählt einmal (ebenso zwei, die weniger als eine Sekunde auseinander liegen). Zwei
  Dinge werden übersehen: ein Schnitt des Bildes genau in dem Augenblick, in dem sich die Größe ändert,
  und ein schwarzes Bild oder eine Stille, die die Änderung in zwei Teile trennt, die beide kürzer sind
  als die kleinste Dauer der Empfindlichkeit
  ([Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle),
  auf Englisch).
* Es startet ffmpeg, also muss ffmpeg installiert sein ([ffmpeg installieren](02-installing.md#ffmpeg-installieren)).
  Fehlt einer ffmpeg-Version der Filter einer Methode, nennt die Meldung ihn („Dieses „ffmpeg“ kann diese
  Erkennung nicht ausführen: Ihm fehlt der Filter „scdet“.“).
* Ein Fehler erscheint rot unter der Tabelle. Zitiert er einen langen Dateipfad, bricht die Meldung
  innerhalb des Bereichs um, und wer mit der Maus darauf zeigt, sieht den ganzen Text.

Die Einstellungen wurden an eigens dafür erstellten Testvideos geprüft, nicht an einer Sammlung echter
Aufzeichnungen. Ein schwarzes Bild oder eine Stille von einem Bruchteil einer Sekunde wird bei **Normal**
übersehen und braucht vielleicht **Hoch**; eine Aufzeichnung mit schwarzen Balken um das Bild oder mit
Rauschen braucht vielleicht eine andere Stufe. **Niedrig** und **Hoch** sind Ausgangspunkte. Das Bild über
der Liste zeigt jedes Kapitel: Sehen Sie sie sich also an, bevor Sie weitermachen. Das [Handbuch für
Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound)
(auf Englisch) nennt die Werte hinter jeder Stufe.

Bei einem Video, das **ohne Neukodierung kopiert** wird, rückt jedes Kapitel auf das nächste
Schlüsselbild, wie bei eingetippten Kapiteln. Erkannte Kapitel liegen mindestens 30 Sekunden auseinander
(der kleinste **Mindestabstand**), und ein Video, das sich kopieren lässt, hat mindestens jede Sekunde ein
Schlüsselbild, sodass sie in der Praxis nicht auf dasselbe fallen. Kapitel, die Sie eintippen oder mit
**Hier hinzufügen** hinzufügen, können näher beieinander liegen: Fallen zwei von ihnen auf dasselbe
Schlüsselbild, kodiert BDStyler das Video, statt es zu kopieren.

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
