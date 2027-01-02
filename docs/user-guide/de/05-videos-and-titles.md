# 5. Videos und Titel

Jedes Video der Disc ist ein **Titel**. Dieses Kapitel zeigt, wie Sie Videos hinzufügen und einstellen,
was der Zuschauer in jedem findet: Kapitel, Tonspuren und Untertitel. Ein Titel kann auch eine
[Diashow aus Fotos](#foto-diashows-experimentell) sein.

## Videos hinzufügen

* Klicken Sie in der Werkzeugleiste auf **Videos hinzufügen** (oder auf die Schaltfläche in der Kopfzeile
  **Titel & Videos**, links) und wählen Sie eine oder mehrere Dateien.
* Oder ziehen Sie die Dateien aus Ihrem Dateimanager und legen Sie sie im Fenster ab.

BDStyler nimmt die üblichen Videodateien an: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv` und jede andere Datei, die ffmpeg liest (wählen Sie **Alle Dateien** im Öffnen-Fenster).

Stammt das Projekt aus einer Vorlage, füllen die Videos zuerst ihre **Platzhalter** (die Titel, die auf
ein Video warten), in der natürlichen Reihenfolge ihrer Dateinamen: `Folge 2` kommt vor `Folge 10`.
Benennen Sie Ihre Dateien in der gewünschten Reihenfolge, oder füllen Sie die Platzhalter einzeln.
Überzählige Videos werden zu neuen Titeln am Ende der Liste.

### Ein Video zuweisen oder ersetzen

* Doppelklicken Sie im linken Bereich auf einen Platzhalter, oder wählen Sie ihn aus und klicken Sie
  rechts auf der Registerkarte **Titel** auf **Video auswählen…** (oder klicken Sie mit der rechten
  Maustaste auf den Platzhalter).
* Bei einem Titel, der schon ein Video hat, heißt die Schaltfläche **Video ersetzen…**. Der Titel behält
  seinen Namen, was auf ihn folgt, und die Schaltflächen, die zu ihm führen.

### Einen leeren Platzhalter hinzufügen

Für eine [eigene Vorlage](06-menus.md#ihre-menüs-als-vorlage-speichern) mit mehr Titeln, als Sie Videos
haben, fügen Sie selbst **leere Platzhalter** hinzu: Klicken Sie auf **Leeren Platzhalter hinzufügen**, die
Schaltfläche mit dem gestrichelten Quadrat in der Kopfzeile **Titel & Videos** (oder klicken Sie mit der
rechten Maustaste auf diese Kopfzeile und wählen Sie den Befehl). Am Ende der Liste erscheint ein Titel,
nach seinem Platz benannt (**Video 3** für den dritten) und mit **(auszuwählen)** gekennzeichnet. Benennen
Sie ihn auf der Registerkarte **Titel** um und geben Sie ihm dann auf Ihrem Menü eine Schaltfläche, die ihn
abspielt ([Schaltflächen](07-buttons.md)): Vorher führt keine Schaltfläche zu ihm. Danach hinzugefügte
Videos füllen zuerst die freien Platzhalter.

### Die Namen der Videos

Ein Text oder eine Schaltfläche kann **den Namen eines Videos zeigen**: Wird der Titel umbenannt, ändert sich
der Text sofort. Die Überschrift „Filmtitel“ und die Videoschaltflächen der Vorlagen von BDStyler tun das. Bei
einem anderen Text oder Knopf wählen Sie das Video auf der Registerkarte **Eigenschaften** bei **Videoname**.
Ein von Hand geschriebener anderer Text löst die Verknüpfung; **Strg+Z** stellt sie wieder her.

Die Namen können aus einer **Liste** kommen: eine reine Textdatei (keine RTF-Datei), ein Name pro Zeile, in
der Reihenfolge der Videos; eine leere Zeile behält den Namen dieses Videos.

* **Neues Projekt**: Haken Sie auf der Seite **Neu** **Videos nach einer Liste benennen** an und wählen Sie die
  Datei. BDStyler merkt sie sich: Ändern Sie ihren Inhalt, bevor Sie die nächste Disc anlegen.
* **Offenes Projekt**: Klicken Sie oben in **Titel & Videos** auf die Schaltfläche mit der Liste (oder klicken
  Sie mit der rechten Maustaste auf diese Kopfzeile und wählen Sie **Videos nach einer Liste benennen…**). Auch
  die Schaltflächen, die den alten Namen eines Videos trugen, folgen ihm, außer denen eines Pop-up-Menüs,
  das Sie von Hand geändert haben. **Strg+Z** macht alles rückgängig.
* In der Befehlszeile: [`bdstyler-cli new --names`](../../advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos).

### Entfernen, was Sie nicht brauchen

* **Leere Platzhalter entfernen**, eine Schaltfläche in der Kopfzeile **Titel & Videos**, die erscheint,
  solange manche leer sind, entfernt jeden Titel, der noch kein Video hat, und die Schaltflächen, die zu
  ihm führten, sowie eine Seite mit Videos, auf der keines mehr ist (außer ohne sie wäre ein Menü oder ein
  Video nicht mehr erreichbar); eine Schaltfläche, die zu einer solchen Seite führte und außerdem eine Ton-
  oder Untertitelspur wählt, bleibt und führt zum Hauptmenü. Was danach
  kam, wird neu verbunden: Ein Titel, der zu einem leeren Platzhalter weiterging, macht mit dem nächsten Video
  weiter, das bleibt, oder kehrt zum Menü zurück, und eine
  [Titelreihe](07-buttons.md#titel-nacheinander-abspielen) verliert die leeren Platzhalter. In einer Serie mit
  sechs Folgen, von denen Sie vier gefüllt haben, spielt **Alle abspielen** dann diese vier.
* **Löschen**, im Menü eines Rechtsklicks auf einen Titel (oder die Taste **Entf**), löscht diesen Titel.
  Die Schaltflächen, die zu ihm führten, bleiben ohne Ziel: Ihre Aktion lautet auf der Registerkarte
  **Eigenschaften** **Einen Titel abspielen (nicht gefunden)**, und auf der Disc würden sie nichts tun.
  Geben Sie ihnen eine andere Aktion oder löschen Sie sie ebenfalls. Eine Titelreihe verliert ihn einfach.
  Wenn der Titel die Disc gestartet hat ([weiter unten](#wiedergabe)), startet die Disc wieder mit dem
  Hauptmenü.

## Foto-Diashows (experimentell)

Ein Titel kann auch eine **Diashow** sein: Ihre Fotos, eines nach dem anderen, auf Wunsch mit Musik. Neu in
2.11.0, **experimentell: noch nie auf einem Player ausprobiert**.

### Eine Diashow anlegen

* Klicken Sie mit der rechten Maustaste auf die Kopfzeile **Titel & Videos**, links (oder auf eine freie
  Stelle ihrer Liste), wählen Sie **Diashow hinzufügen…** und dann die Fotos. Der Befehl steht auch unter
  **Befehl suchen** (**Alt+Q**, auf einem Mac **⌥Q**) und auf einem Mac im Menü **Titel**; die Werkzeugleiste
  hat dafür keine Schaltfläche.
* Der Titel wird unter dem Namen **Diashow** am Ende der Liste hinzugefügt. Die Fotos werden nach ihren
  Dateinamen sortiert, `IMG_2` vor `IMG_10`.
* Ein Platzhalter einer Vorlage, ein Titel noch ohne Video, kann stattdessen eine Diashow aufnehmen:
  **Fotos auswählen…**, auf seiner Registerkarte **Titel** oder in seinem Rechtsklickmenü. Er behält seinen
  Namen, was an seinem Ende geschieht und die Schaltflächen, die zu ihm führen.

BDStyler nimmt Bilder in den Formaten JPEG, PNG, WebP, BMP, TIFF und GIF an (von einem animierten GIF oder
PNG nur das erste Bild; kein animiertes WebP, kein HEIC). Ein hochkant aufgenommenes Foto wird richtig herum
gedreht. Eine Diashow fasst höchstens 999 Fotos.

### Ihre Fotos, Anzeigedauern und Musik

Wählen Sie den Titel aus: Die Registerkarte **Titel** listet unter **Fotos** seine Fotos auf, jedes mit einem
Vorschaubild und seiner Dauer.

* **Hinzufügen…** und **Entfernen** fügen Fotos hinzu und nehmen sie weg; die Pfeile **Nach oben** und
  **Nach unten** oder das Ziehen einer Zeile ändern ihre Reihenfolge. Aus dem Dateimanager gezogene
  Bilddateien landen dort, wo Sie sie ablegen. In der Liste wirken die Tasten **Entf** (entfernen),
  **Strg+↑** und **Strg+↓** (verschieben, auf einem Mac **⌘**) und **Strg+A** (alles auswählen).
* **Dauer**: wie lange jedes ausgewählte Foto gezeigt wird, zunächst 5 Sekunden, Überblendungen
  eingeschlossen. **Auf alle Fotos anwenden** gibt allen diese Dauer.
* **Übergang**: **Überblenden** von einem Foto zum nächsten (die Voreinstellung), über die **Dauer der
  Überblendung** (zunächst 1 Sekunde, von 0,2 bis 5), oder **Harter Schnitt**. Ein Foto bleibt mindestens
  1 Sekunde und mindestens doppelt so lange wie die Überblendung: BDStyler verlängert kürzere und sagt es.
* **Skalierung**: **Einpassen** (die Voreinstellung: das ganze Foto, mit schwarzen Balken darum, wenn es ein
  anderes Seitenverhältnis hat), **Füllen (beschneiden)** oder **Strecken**.
* **Musik**: **Auswählen…** wählt eine Tondatei, die bis zum Ende der Diashow wiederholt und dann
  ausgeblendet wird; **Entfernen** nimmt sie weg. Ohne Musik ist die Diashow stumm.

Jede Änderung ist ein Schritt für **Strg+Z**. Ein Foto, das fehlt oder nicht gelesen werden kann, sagt es in
seiner Zeile.

**Durch ein Video ersetzen…**, auf der Registerkarte **Titel** unter **Datei**, macht aus dem Titel wieder ein
Video: Nach einer Rückfrage entfernt es die Fotos, ihre Anzeigedauern und die Musik (**Strg+Z** holt sie
zurück). Eine Diashow braucht keine Analyse und hat keine Einstellungen für Video, Deinterlacing oder
Tonspuren. Untertiteldateien und das Pop-up-Menü funktionieren wie bei einem Video.

### Auf der Disc

* **Jedes Foto ist ein Kapitel** (**Foto 1**, **Foto 2** …), sodass die Tasten **Weiter** und **Zurück** der
  Fernbedienung von Foto zu Foto springen. Sie können diese Kapitel umbenennen, aber keine hinzufügen,
  verschieben oder löschen.
* Beim Kompilieren erstellt BDStyler zuerst das Video der Diashow und kodiert es dann wie jedes Video. Das
  braucht während der Arbeit etwas zusätzlichen Platz im Ordner der Disc
  ([Die Disc erstellen](09-making-the-disc.md#kompilieren)).
* Die Prüfungen weisen darauf hin, dass die Diashow experimentell ist, und halten die Kompilierung an, wenn
  ein Foto oder die Musik fehlt (öffnen Sie das Projekt erneut, um fehlende Dateien in einem Ordner zu
  suchen). Ein Foto oder eine Musik, die nicht gelesen werden kann, hält die Kompilierung an, sobald BDStyler
  dort ankommt, mit einer Meldung, die sagt, um welche Datei es geht.
* Die **Android**-Anwendung zeigt eine am Computer erstellte Diashow an und kompiliert sie, kann aber keine
  erstellen und ihre Fotos nicht ändern ([unter Android](12-android.md)). Eine aus dem Projekt gemachte
  [Vorlage](06-menus.md#ihre-menüs-als-vorlage-speichern) behält an ihrer Stelle einen leeren
  Videoplatzhalter.

## Die Analyse eines Videos

Wird ein Video hinzugefügt, liest BDStyler es mit ffprobe: seine Länge, sein Bild, seine Tonspuren, seine
Untertitel und seine Kapitel. Das Ergebnis zeigt sich als farbiger Punkt vor dem Titel, im linken Bereich,
und in Worten neben **Analyse** auf der Registerkarte **Titel**:

* **○ Video noch auszuwählen** (grauer Punkt; bernsteinfarben beim Platzhalter, der als Nächster zu füllen
  ist): ein Platzhalter einer Vorlage, noch ohne Video.
* **✓ konform** (grüner Punkt): Bild und Ton folgen schon den Blu-ray-Regeln.
* **↻ zu konvertieren** (bernsteinfarbener Punkt): Das Video wird beim Erstellen der Disc umgewandelt. Das
  ist bei fast jedem Video normal: Telefone, Kameras und das Internet verwenden andere Formate als Blu-ray.
* **⚠ erzwungene Kopie** (bernsteinfarbener Punkt): Das Video wird ohne Neukodierung kopiert, obwohl es die
  Prüfungen einer Kopie nicht besteht: Sie haben **Kopie erzwingen** auf der Registerkarte **Titel** angehakt.
* **✗ keine Videospur** (roter Punkt): Die Datei enthält kein Bild, etwa eine Tondatei.
* **✗ erzwungene Kopie unmöglich** (roter Punkt): Die Disc kann dieses Video nicht so übernehmen, die
  Kompilierung würde abbrechen.
* **? nicht analysiert** (grauer Punkt): ffprobe konnte die Datei nicht lesen, oder ffmpeg wurde nicht
  gefunden. Der Titel wird trotzdem hinzugefügt, und die Statusleiste sagt, was schiefging. Ohne ffprobe
  (ffmpeg nicht installiert oder sein Ordner nicht angegeben) meldet das ein Fenster und bietet an, die
  **Einstellungen** zu öffnen.

Der Punkt ist bei ✓ und ○ rund und hat bei den anderen eine eigene Form, damit die Farbe nicht das einzige
Zeichen ist: eine Raute für ↻, ein Quadrat für ⚠, ein Dreieck für ✗ und ein kurzer Balken für ?. Ein mit
↻, ⚠ oder ✗ markierter Titel sagt es auch in Worten hinter seinem Namen, wenn der Bereich breit genug ist,
und der Tooltip jedes Titels tut es ebenfalls.
Zeigen Sie mit der Maus auf den Titel, um Einzelheiten zu lesen, oder klicken Sie auf der Registerkarte
**Titel** auf **Bericht…** (**Analysebericht…** im Rechtsklickmenü des Titels) für den vollständigen Bericht
über jede Spur. Bei einem Video, das nicht die Bildrate der Disc hat, sagt der Bericht auch, was mit seinen
Bildern geschieht (**Bildrate: …**, direkt unter der Zeile des Videos), und bei einem Video aus
Halbbildern, ob es deinterlaced wird (**Deinterlacing: …**). **Erneut analysieren** liest die Datei noch
einmal, nachdem Sie sie ersetzt oder ffmpeg repariert haben.

## Die Registerkarte Titel

Wählen Sie im linken Bereich einen Titel aus: Die Registerkarte **Titel** des Bereichs Eigenschaften, rechts,
zeigt alles, was ihn betrifft, in Abschnitten, die Sie einklappen können. Jede Änderung lässt sich mit
**Strg+Z** rückgängig machen.

![Die Registerkarte Titel: Name, Datei und ihre Analyse, ob der Titel die Disc startet und was an seinem Ende geschieht, die Kapitel sowie die Ton- und Untertitelspuren](../../images/de/title-panel.webp)

### Name, Datei und Analyse

* **Name**: der Name des Titels in BDStyler (im linken Bereich, in den Aktionen der Schaltflächen). Der
  Zuschauer sieht ihn nur in den Texten, die [ihn zeigen](#die-namen-der-videos).
* **Datei**: das Video, mit **Video auswählen…** (oder **Video ersetzen…**).
* **Analyse**: das Ergebnis der Analyse, mit **Erneut analysieren** und **Bericht…**.

### Wiedergabe

* **Beim Start der Disc abspielen**: Die Disc beginnt mit diesem Titel, vor jedem Menü: ein Intro, auf das
  das Menü folgt, oder der Film selbst. Wenn der Titel endet, geht der Player dorthin, wohin **Am Ende** es
  sagt (standardmäßig zum Hauptmenü), und die Taste **Top Menu** zeigt weiterhin das Hauptmenü. Nur ein
  Titel startet die Disc: Wenn Sie das Häkchen bei einem anderen Titel setzen, übernimmt dieser den Start;
  entfernen Sie es, startet die Disc wieder mit dem Hauptmenü. Der Befehl steht auch im Rechtsklickmenü
  des Titels, und der linke Bereich vermerkt **startet die Disc** bei dem Titel, der die Disc startet.
  BDStyler sperrt während dieses Titels keine Taste der Fernbedienung; je nach Player kann der Zuschauer
  ihn also womöglich überspringen. **Eine Disc, die mit einem Titel startet, wurde noch nicht auf einem
  Player ausprobiert**; die Simulation spielt ihn auch nicht ab, denn sie beginnt mit dem geöffneten Menü.
* **Am Ende**: was der Player tut, wenn der Titel endet:
  * **Zurück zum Hauptmenü** (die übliche Wahl);
  * **Menü „…“**: ein anderes Menü, etwa das Kapitelmenü oder das der Extras;
  * **„…“ abspielen**: ein anderer Titel, um Folgen oder die Momente einer Hochzeit aneinanderzureihen (eine
    Schaltfläche kann auch mehrere [Titel nacheinander](07-buttons.md#titel-nacheinander-abspielen) abspielen,
    ohne zu ändern, was am Ende eines allein abgespielten Titels geschieht);
  * **Wiedergabe beenden**.
* **Video**: wie das Bild verarbeitet wird.
  * **Automatisch (bei Bedarf konvertieren)**: Das Video wird ins Blu-ray-Format umgewandelt. Behalten
    Sie diese Wahl.
  * **Immer neu kodieren**: heute dasselbe wie **Automatisch**: Das Bild wird immer umgewandelt.
  * **Ohne Neukodierung kopieren (experimentell)**: Ein Video, das schon im Blu-ray-Format der Disc
    vorliegt, wird unverändert kopiert, ohne jeden Verlust und viel schneller. BDStyler prüft es Bild für
    Bild; passt es nicht, wird es trotzdem umgewandelt, mit einer Warnung, die sagt, warum. Seit
    BDStyler 1.3.0 lassen sich H.264-Videos in diesen Formaten kopieren:
    * **1920 × 1080, progressiv, mit 23,976** Bildern pro Sekunde;
    * **1440 × 1080, progressiv, mit 23,976**, mit Pixeln, die als 4:3 gekennzeichnet sind (das Bild wird
      in 16:9 gezeigt: So zeichnen manche Camcorder auf);
    * **1920 × 1080, interlaced, mit 25 oder 29,97** Bildern pro Sekunde, auf einer Disc mit derselben
      Bildrate (ein echtes Interlaced-Video: Seine Halbbilder bleiben so, wie die Datei sie hat);
    * auf einer **720p-Disc** ([weiter unten](#gut-zu-wissen)) **1280 × 720, progressiv**, mit der
      Bildrate der Disc (23,976, 50 oder 59,94).

    Ein Video mit einer anderen Größe, einer anderen Bildrate als der der Disc oder einem anderen Format als
    dem der Disc (ein 720p-Video auf einer 1080-Disc oder umgekehrt) wird umgewandelt; ebenso ein Video mit
    24 Bildern pro Sekunde, einer Bildrate, die die Bibliothek, die die Disc schreibt, nicht deklarieren
    kann. Ein Video, das in getrennten Halbbildern kodiert ist (Field Pictures, eine Kodierung, die manche
    Kameras und Fernsehaufnahmen verwenden), wird ebenfalls nicht als kopierbar erkannt. Ganze Bilder, die
    als interlaced gekennzeichnet sind (manche Kameras und Fernsehdateien, und was BDStyler selbst mit 25
    und 29,97 schreibt), dagegen schon: Bei 1920 × 1080 mit 25 oder 29,97 liest BDStyler, wie sie kodiert
    sind, und kopiert das Video wie ein Interlaced-Video (ein Titel, den eine frühere Version angelegt hat,
    braucht **Erneut analysieren**). Eine Datei aus einer Kamera oder aus dem Fernsehen hält vielleicht
    nicht jede Regel der Kopie ein: Die Prüfungen eines Titels sagen, welche ihr fehlt. **Jedes Format ist
    experimentell**: Ein kopiertes 1080p-Video mit 23,976 wurde von zwei Playern abgespielt, und **kein
    anderes kopiertes Format wurde bisher auf irgendeinem Player ausprobiert**: Probieren Sie eine solche
    Disc auf Ihrem aus. Bei einer [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell)
    passt auch ein Video nicht, dessen durchschnittliche Rate oder dessen angegebene Spitzenrate über 16
    Mbit/s liegt.

    Ein Video, das die Prüfungen nicht besteht, lässt sich trotzdem kopieren: Haken Sie **Kopie erzwingen
    (auf eigenes Risiko)** an, unter der Einstellung **Video** (das Kästchen ist verfügbar, solange der
    Titel auf **Ohne Neukodierung kopieren** steht). Nur was die Disc deklariert, zählt noch: H.264 sowie
    Größe, Abtastart und Bildrate eines der Formate oben (mit zwei Ausnahmen außerhalb der Norm, siehe
    unten). Der Titel zeigt dann **⚠ erzwungene Kopie** neben **Analyse**, und in der Liste **Titel &
    Videos** hat er einen bernsteinfarbenen Punkt und dieselben Worte hinter seinem Namen. Kann die Disc das
    Video nicht so übernehmen (ein 720p-Video auf einer 1080-Disc zum Beispiel) oder verlangt der Titel, es
    umzuwandeln (**Immer Deinterlacing**), zeigt der Titel an denselben Stellen **✗ erzwungene Kopie
    unmöglich**, mit einem roten Punkt, und der Tooltip der Liste sagt, warum; die Kompilierung bricht
    gleich am Anfang ab und nennt den Grund und was zu tun ist (ist das Video im Format einer anderen Disc
    als Ihrer, nennt die Meldung die Disc, die im Kompilierfenster zu wählen ist: Ein 1280 × 720-Video mit
    50 Bildern pro Sekunde braucht eine 720p-Disc mit 50): Anstelle der Kopie wird kein Video kodiert.
    Dasselbe gilt, wenn die Prüfung des kopierten Clips ergibt, dass er sich nicht verwenden lässt (Kapitel
    auf demselben Schlüsselbild, ein erstes Bild, das sich nicht zu einem IDR-Bild machen lässt). Ohne das
    Kästchen wird ein Video, das diese Prüfung ablehnt, kodiert; der Bericht der Kompilierung sagt es und
    sagt auch, wann das Anhaken des Kästchens die Kopie behalten hätte. **Keine erzwungene Kopie wurde auf
    einem Player ausprobiert.**

    **1080p mit 25 oder 29,97 Bildern pro Sekunde (experimentell, außerhalb der Blu-ray-Norm).** Viele
    Kameras, Telefone und Schnittprogramme schreiben progressives H.264 in 1920 × 1080 mit 25 oder 29,97
    Bildern pro Sekunde. Blu-ray kennt diese Bildraten nur als 1080i, ein solches Video wird deshalb
    normalerweise umgewandelt. Mit **Kopie erzwingen** kommt es so, wie es ist, auf eine **1080**-Disc mit
    derselben Bildrate (Blu-ray oder DVD): Wählen Sie diese Bildrate im Kompilierfenster. Nur die Dateien
    dieses Titels deklarieren es als 1080p; die Menüs und die anderen Titel behalten das 1080i der Disc. Ein
    Video, das laut seiner Datei gedreht gezeigt werden soll, wird abgelehnt. Die Prüfungen der Kompilierung
    warnen davor. **Mit einer solchen Disc wurde noch kein Player ausprobiert, und Ihrer kann die Wiedergabe
    verweigern**: Probieren Sie eine auf einer wiederbeschreibbaren Disc, bevor Sie mehrere brennen.

    **1080p mit 50 oder 59,94 Bildern pro Sekunde (experimentell, außerhalb der Blu-ray-Norm).** Viele Kameras
    zeichnen progressives H.264 in 1920 × 1080 mit 50 oder 59,94 Bildern pro Sekunde auf (oft als
    `.MTS`-Dateien). Blu-ray kennt bei diesen Bildraten kein 1080p, ein solches Video wird deshalb normalerweise
    umgewandelt. Mit **Kopie erzwingen** kommt es so, wie es ist, auf eine **1080**-Blu-ray (nicht auf eine DVD), egal welche Bildrate
    die Disc hat. Das Video muss H.264 sein (Profil Main oder High, 4:2:0 mit 8 Bit, höchstens Level 4.2),
    1920 × 1080, progressiv, mit konstant 50 oder 59,94 Bildern pro Sekunde (genau 60 ist nicht möglich).
    Es darf außerdem im Schnitt nicht mehr als 40 Mbit/s Video haben (die Dateien mancher Kameras haben 50 und
    mehr) und darf kein Video sein, das laut seiner Datei gedreht gezeigt werden soll, wie ein mit dem
    hochkant gehaltenen Telefon gefilmtes: Eine Kopie dreht die Bilder nicht. In beiden Fällen bricht die
    Kompilierung ab: Lassen Sie den Haken weg, und ein solches Video wird umgewandelt.
    Nur die Dateien dieses Titels deklarieren das; die Menüs und die anderen Titel behalten Format und
    Bildrate der Disc. Die Prüfungen der Kompilierung weisen darauf hin, und der Bericht des Titels sagt,
    dass es außerhalb der Norm liegt. **Kein Player wurde mit einer solchen Disc ausprobiert, und Ihrer könnte die Wiedergabe verweigern**:
    Probieren Sie eine auf einer wiederbeschreibbaren Disc (BD-RE), bevor Sie mehrere brennen. Eine
    720p-Disc nimmt es nicht.

    Ein Video, das mit einem I-Bild beginnt, das kein IDR-Bild ist (ein mitten in einer Bildgruppe
    geschnittener Film, wie ihn ein Werkzeug hinterlässt, das ohne Kodierung schneidet), kann eine Disc so
    nicht starten. Eine erzwungene Kopie macht dieses erste Bild zu einem IDR-Bild, ohne etwas neu zu
    kodieren: Die Nummern der Bilder werden vom ersten bis zum nächsten IDR-Bild neu geschrieben, bei den
    meisten solcher Filme (geschnitten aus einer x264-Kodierung mit offenen GOPs) also im ganzen Video;
    die wenigen Bilder, die dem ersten auf dem Bildschirm vorausgehen, höchstens 16, werden entfernt; die
    übrigen Bilder sind genau die der Quelle. Es wird nichts dekodiert oder kodiert, aber das Video wird
    einmal mehr gelesen und geschrieben: Rechnen Sie mit etwa einer Minute je 3 bis 4 GB Video, wenn das
    ganze Video neu geschrieben wird (mehrere Minuten für einen Spielfilm), mit viel weniger, wenn bald
    nach dem Anfang ein weiteres IDR-Bild folgt, und mit etwa zehn Sekunden mehr für die Prüfung (das
    Dekodieren von bis zu 15 Sekunden des Ergebnisses). Solange er läuft, braucht der Schritt im
    Arbeitsordner Platz für eine weitere Kopie des Videos. Ein Hinweis sagt, wie viele Bilder entfernt
    wurden und bis wohin die Nummern neu geschrieben wurden. Ist das nicht möglich (die meisten Videos in
    CAVLC, die x264 mit cabac=0 schreibt, in Halbbildern kodierte Bilder oder ein erstes Bild, dem die
    Parametersätze fehlen und die eine zweite Kopie des Videos nicht liefern kann), bricht die
    Kompilierung ab und nennt den Grund. Ohne das Kästchen wird ein solches Video wie bisher kodiert.
    **Auch das wurde auf keinem Player ausprobiert.**
* **Deinterlacing**: was mit einem Video geschieht, das in Halbbildern gefilmt wurde (alte Camcorder,
  Fernsehaufnahmen, DVDs), wenn es umgewandelt wird.
  * **Automatisch (nach der Analyse)**: Das Video wird deinterlaced, wenn die Analyse sagt, dass es
    interlaced ist, und sonst unverändert gelassen. Behalten Sie diese Wahl. Ein Film, der telecined
    wurde (24 Bilder pro Sekunde, auf 29,97 verteilt), wird nicht erkannt. Ein Video aus ganzen Bildern,
    das so aufgezeichnet wurde, als wäre es interlaced (manche Camcorder und Fernsehdateien tun das,
    „PsF“), wird ebenfalls umsonst deinterlaced: Wählen Sie dafür **Kein Deinterlacing**.
  * **Kein Deinterlacing**: Das Video wird unverändert umgewandelt; ein Interlaced-Video behält feine
    waagerechte Streifen bei Bewegung.
  * **Immer Deinterlacing**: für eine Datei, die die Analyse als progressiv bezeichnet, deren Bilder aber
    diese Streifen zeigen. Bei einem wirklich progressiven Video verliert das Bild etwas vertikale
    Schärfe.
  * **Natives 1080i (experimentell)**: Das Video wird als echtes 1080i geschrieben, aus Halbbildern
    (Fields). **Teilweise auf einem Player abgespielt** (mit 25 Bildern pro Sekunde, mit den Halbbildern
    eines interlaced Videos: Die Disc startete und der Film lief, mehr wurde nicht geprüft), und **noch auf
    keinem Player ausprobiert** bei 29,97 oder für Halbbilder, die aus einem progressiven Video gebildet
    werden. Verwenden Sie es also für eine Testdisc, nicht für
    eine Disc, auf die es ankommt. Es funktioniert nur auf einer **1080**-Disc mit **25 oder 29,97 Bildern
    pro Sekunde** (ein neues Projekt ist eine 1080-Disc mit 23,976: Ändern Sie das mit **Bildrate** im
    Fenster **Disc kompilieren**, siehe [Die Disc erstellen](09-making-the-disc.md#kodierung)) und in
    einem von zwei Fällen. Ein **interlaced** Video, das schon 1920 × 1080 hat, in den üblichen 4:2:0-Farben,
    mit derselben Bildrate wie die Disc (1080i mit 25 auf einer 25-Disc, mit 29,97 auf einer 29,97-Disc),
    behält seine Halbbilder, statt deinterlaced zu werden. Bei einem **progressiven** Video mit doppelt so
    hoher Bildrate wie die Disc (50 Bilder pro Sekunde auf einer 25-Disc, 59,94 oder 60 auf einer
    29,97-Disc) wird jedes seiner Bilder zu einem Halbbild, sodass seine ganze Bewegung erhalten bleibt;
    ohne diese Wahl würde die Hälfte seiner Bilder weggelassen. Sonst verfährt BDStyler wie bei
    **Automatisch**, und die Prüfungen sagen Ihnen, warum (ebenso bei einer 720p-Disc, die überhaupt keine
    Halbbilder hat). Bei **Ohne Neukodierung kopieren** wird ein Interlaced-Video, das die Kopie annimmt
    (oben), mit seinen Halbbildern kopiert, was diese Wahl verlangt; ein progressives Video, das zu
    Halbbildern verwoben werden müsste, lässt sich nicht kopieren und wird umgewandelt.
    Das [Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental)
    (auf Englisch) hat die Einzelheiten.

  Das Bild über den Kapiteln ist deinterlaced oder nicht, so wie es eine Kodierung des Titels täte. Ein
  ohne Neukodierung kopiertes Video durchläuft keinen Filter, wird also nicht deinterlaced, und ein
  Interlaced-Video behält seine Halbbilder, was auch immer das Bild über den Kapiteln zeigt. Bei **Immer
  Deinterlacing** wandelt BDStyler das Video um, statt es zu kopieren, und sagt das (bei einem Titel mit
  erzwungener Kopie bricht die Kompilierung stattdessen ab).

### Pop-up-Menü

Ein **Pop-up-Menü** öffnet sich über dem Film, während er läuft: Der Zuschauer drückt die **Pop-up**-Taste der
Fernbedienung, ändert die Sprache, die Untertitel oder das Kapitel, und der Film läuft die ganze Zeit hinter
dem Menü weiter. Das erspart den Umweg über das Hauptmenü. Jeder Titel hat sein eigenes; während eines Titels
ohne Pop-up-Menü tut die Taste nichts.

> [!WARNING]
> **Pop-up-Menüs sind experimentell: Sie wurden bisher auf sehr wenigen Playern ausprobiert.** Software liest
> die Discs zurück und findet darin das Menü, das BDStyler gemeint hat; was ein Player im Wohnzimmer daraus
> macht, sagt das nicht. Probieren Sie eine solche Disc auf Ihrem aus, möglichst zuerst eine
> [wiederbeschreibbare Disc](10-burning.md#welche-disc-kaufen), bevor Sie mehrere brennen.

* **Pop-up-Menü erstellen** macht ein fertiges Menü und öffnet es im Editor. Es ist eine dunkle Leiste am
  unteren Rand des Bildes, mit:
  * einer Zeile für den **Ton**, wenn der Titel mehr als eine Tonspur auf der Disc hat: eine Schaltfläche je
    Spur, nach ihrer Sprache benannt;
  * einer Zeile für die **Untertitel**, wenn der Titel welche auf der Disc hat: **Keine**, dann eine
    Schaltfläche je Spur;
  * einer Zeile für die **Kapitel**, wenn der Titel mehr als eines hat: eine Schaltfläche je Kapitel, mit
    seiner Nummer (höchstens die ersten 60);
  * einer Zeile für die **Videos**, wenn die Disc noch andere hat: eine Schaltfläche je Video, mit seinem
    Namen (ein langer wird gekürzt);
  * **Hauptmenü**, wenn die Disc ein Menü hat, **Von Anfang an**, das den Titel noch einmal von vorn
    abspielt, und **Schließen**.

  Wenn nicht für alle Platz ist, haben die letzten Kapitel oder Videos keine Schaltfläche.
* **Pop-up-Menü bearbeiten**, das an die Stelle der ersten Schaltfläche tritt, öffnet das Menü des Titels im
  Editor. Es wird wie die anderen geändert: [Menüs](06-menus.md#das-pop-up-menü-eines-titels) sagt, was daran
  anders ist, und [Schaltflächen](07-buttons.md#im-pop-up-menü-eines-titels), was seine Schaltflächen tun.
* **Pop-up-Menü neu erstellen** setzt ein neues fertiges Menü an seine Stelle. Das ist selten nötig: Solange
  Sie im Menü nur die Farben sowie Kontur und Schatten der Beschriftungen geändert haben, folgt es dem Titel
  von selbst (seinen Spuren, seinen Kapiteln, seinem Video und den anderen Videos der Disc, die hinzugefügt,
  entfernt oder umbenannt werden). Ein Menü, das Sie auf andere Weise geändert haben, bleibt, wie Sie es
  gelassen haben: Neu erstellen bringt es auf den neuesten Stand, und was Sie darin geändert haben, geht
  verloren (**Strg+Z** holt es zurück).
* **Pop-up-Menü entfernen** nimmt es dem Titel weg, sobald Sie bestätigt haben.

Auch das Rechtsklickmenü eines Titels, im linken Bereich, erstellt, bearbeitet und entfernt sein Pop-up-Menü,
und in der Zeile eines Titels, der eines hat, steht **Pop-up-Menü**.

Viele Fernbedienungen haben nur eine Taste für beide Menüs (**TOP MENU / POP-UP MENU**). Während eines Titels
mit Pop-up-Menü öffnet diese Taste es und geht nicht zum Hauptmenü: Deshalb hat das fertige Menü eine
Schaltfläche **Hauptmenü**. Wenn Sie Ihr eigenes zeichnen, behalten Sie eine solche Schaltfläche.

Ein Pop-up-Menü hat die Größe der Bilder der Disc. Ein Video, das in einer anderen Größe **kopiert** wird
(1440 × 1080: siehe **Video**, weiter oben), behält seine eigene, und ein Player zeigt das Menü dann womöglich
nicht; die Prüfungen sagen es. Stellen Sie **Video** für diesen Titel wieder auf **Automatisch**.

### Kapitel

Die Liste der Kapitel, jedes mit seinem Startzeitpunkt und einem optionalen Namen. Zeitpunkte schreibt
man `Stunden:Minuten:Sekunden.Millisekunden`, etwa `00:05:30.000` für fünfeinhalb Minuten.

* Klicken Sie auf einen Zeitpunkt oder einen Namen, um ihn zu ändern.
* Geben Sie im Feld unter der Liste einen Zeitpunkt ein und klicken Sie auf **Hinzufügen**; bei leerem
  Feld setzt **Hinzufügen** ein Kapitel nach dem letzten.
* **Löschen**, die Schaltfläche mit dem Papierkorb, löscht das ausgewählte Kapitel.
* Die Pfeiltasten wechseln von Zelle zu Zelle, hier wie in den Tabellen der Spuren weiter unten, und die
  **Tab**-Taste verlässt die Tabelle (beim Schreiben in einer Zelle führt **Tab** zur nächsten).

Um die Kapitel in einem Zug zu erzeugen, klappen Sie **Automatisch erstellen** unter diesem Feld auf:

* **Kapitel erstellen** ersetzt alle Kapitel durch eines alle N Minuten (wählen Sie N bei **Alle**).
* **Kapitel der Datei übernehmen** setzt die Kapitel wieder ein, die die Videodatei enthält, falls sie
  welche hat.
* **Kapiteldatei importieren…** ersetzt alle Kapitel durch die einer anderswo erstellten Datei
  ([siehe unten](#kapiteldateien)).
* **Erkennen** sucht im Video selbst nach Schwarzbildern, Stille oder Szenenwechseln und ersetzt alle
  Kapitel durch die gefundenen
  ([weiter unten](#kapitel-anhand-von-bild-und-ton-erkennen)).

Zwei Kapitel können nicht zum selben Zeitpunkt beginnen, und keines nach dem Ende des Videos: BDStyler
lehnt das ab und sagt, warum. Lassen Sie das erste Kapitel bei `00:00:00.000` beginnen, am Anfang des
Videos, wie Player es erwarten.

Unter der Liste erstellt **Kapitelmenü erzeugen…** (seit 2.2.0) die Seiten eines Menüs mit einer
Schaltfläche für jedes Kapitel, mit den Schaltflächen **Vorherige**, **Nächste** und **Zurück** zwischen den
Seiten, damit Sie bei einem Titel mit vielen Kapiteln die Schaltflächen nicht einzeln platzieren müssen. Es
fragt, wie viele Spalten und Zeilen eine Seite hat (zum Einstieg 3 mal 2, höchstens 5 mal 4), zu welchem
Menü **Zurück** führt (oder zu keinem: siehe gleich unten) und, als Experiment, ob jede Schaltfläche ein Bild
des Videos zeigt (seit 2.8.0 auf Wunsch mit dem Namen des Kapitels
[getrennt vom Bild](07-buttons.md#text-getrennt-vom-bild)); die Seiten werden nach Ihrem letzten Menü
hinzugefügt, in einem Schritt zum Rückgängigmachen, im Aussehen Ihres Hauptmenüs (ein
[Video dahinter](06-menus.md#ein-video-hinter-einem-menü) eingeschlossen). **Mit Zurück führt noch nichts zu
ihnen**: Fügen Sie in dem Menü, in dem Sie sie haben möchten, eine Schaltfläche **Zu einem Menü wechseln** zur
ersten Seite hinzu
([Schaltflächen](07-buttons.md)). Die Schaltfläche braucht ein Video mit mindestens zwei Kapiteln; Seiten mit
**Zurück** brauchen außerdem ein Projekt, das ein Menü hat. Wenn Sie die Kapitel danach ändern, heißt
dieselbe Schaltfläche **Kapitelmenü aktualisieren**: Sie fügt die Schaltflächen und die Seiten hinzu oder
nimmt sie weg, die die Kapitel brauchen, und lässt in Ruhe, was Sie an den Seiten geändert haben. Die
Prüfungen vor der Kompilierung warnen, wenn die Seiten nicht mehr aktuell sind, und derselbe Befehl steht
im Rechtsklickmenü des Titels, über **Befehl suchen** und auf einem Mac im Menü **Titel** der Menüleiste.
Diese Seiten wurden noch auf keinem Player ausprobiert ([Menüs](06-menus.md#menüs-verwalten) sagt, was sie
sind und was man mit ihnen tut).

**Kapitelseiten als Menü der Disc.** Auf einem Computer bietet die Liste **Zurück führt zu** auch **Keines:
Die Seiten sind das Menü der Disc** an (schon ausgewählt, wenn Ihr Hauptmenü eine Seite eines Kapitelmenüs
ist). Wählen Sie das, wenn die Disc kein anderes Menü braucht: Die Seiten haben dann kein **Zurück**, die
erste wird das Hauptmenü, und es ist keine Schaltfläche zu platzieren. Machen Sie dasselbe für weitere Titel,
und ihre Seiten bilden eine einzige Folge in der Reihenfolge der Titel: **Nächste** auf der letzten Seite
eines Titels führt zur ersten Seite des folgenden Titels, und **Vorherige** führt zurück. Ein Titel mit
wenigen Kapiteln ergibt eine einzige Seite; **Vorherige** oder **Nächste** hat sie nur, wenn die Folge noch
andere Titel enthält. Ein leeres Hauptmenü, wie das eines neuen Projekts, wird entfernt; eines mit
Inhalt bleibt, aber nichts führt mehr dorthin. Ein Titel, der schon Kapitelseiten hat, bietet stattdessen
**Kapitelmenü aktualisieren** an, das ihr **Zurück** behält: Löschen Sie diese Seiten, erzeugen Sie sie wie
oben neu, und löschen Sie erst danach Ihr altes Hauptmenü, dessen Aussehen die neuen Seiten übernehmen.
Führte **Am Ende** eines Titels oder eine Schaltfläche eines behaltenen Menüs zu einem der gelöschten Menüs,
wählen Sie das Ziel neu: Die Prüfungen von **Disc kompilieren** nennen es.

#### Kapiteldateien

Ein Video ohne eigene Kapitel (etwa die meisten `.ts`-Dateien) kann die Kapitel einer Datei übernehmen, die ein
anderes Programm geschrieben hat, ohne neu verpackt zu werden. BDStyler liest diese Formen, unabhängig vom
Dateinamen:

* den einfachen Text von OGM, mkvmerge und mkvextract (`CHAPTER01=00:05:30.000`, dann `CHAPTER01NAME=…`);
* die XML-Kapitel von Matroska (MKVToolNix);
* den Metadatentext von ffmpeg (`;FFMETADATA1`, dann `[CHAPTER]`);
* je Zeile eine Zeit `HH:MM:SS.mmm` oder `M:SS`, mit oder ohne Namen dahinter;
* je Zeile eine **Bildnummer**, ab 0 gezählt, mit oder ohne Namen dahinter: Sie wird anhand der Bildrate des
  Videos in eine Zeit umgerechnet; das Video braucht also eine konstante Bildrate.

Die Kapitel der Datei ersetzen die des Titels, in einem Schritt für **Strg+Z**. Eine Zeit nach dem Ende des Videos
wird weggelassen, ebenso ein zweites Kapitel zum selben Zeitpunkt; die Meldung sagt, wie viele. Eine Datei, die
sich nicht verwenden lässt, ändert nichts, und die Meldung nennt den Grund, mit der Zeilennummer, wenn eine Zeile
einer Liste, eines OGM-Texts oder der ffmpeg-Metadaten nicht verstanden wird oder eine XML-Zeile fehlerhaft ist.
In der Befehlszeile hat `bdstyler-cli new` die Option `--chapters VIDEO=DATEI`.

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
Überblendungen in Sequenzen gegliedert ist. Es steht in **Automatisch erstellen**, unter **Kapitel der
Datei übernehmen**, mit drei Einstellungen:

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
  innerhalb der Registerkarte um, und wer mit der Maus darauf zeigt, sieht den ganzen Text.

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

* **Das Kästchen** am Anfang einer Zeile: Entfernen Sie das Häkchen, um die Spur von der Disc fernzuhalten.
  Mindestens eine Spur bleibt.
* **Spur** und **Sprache**: Die Sprache ist ein Code aus drei Buchstaben: `ger` (Deutsch), `eng`
  (Englisch), `fre` (Französisch), `spa` (Spanisch), `ita` (Italienisch), `und` (unbestimmt) … Player
  zeigen sie in ihrem Tonmenü an. Korrigieren Sie sie, wenn die Datei `und` angibt.
* **Disc**: die Nummer, die die Spur auf der Disc hat, und was aus ihr wird: unverändert
  **kopiert** (eine Dolby-Digital-Spur, die den Regeln folgt) oder nach Dolby Digital (AC-3) **kodiert**,
  in 5.1 oder Stereo.
* Die Pfeile verschieben eine Spur nach oben oder unten: Die erste Spur spielt der Player standardmäßig,
  und die Nummern sind die, die Schaltflächen wie „Tonspur 2 wählen“ verwenden. Eine Schaltfläche kann einen
  Ton auch nach seiner [Sprache](07-buttons.md#nach-sprache-auswählen) wählen: Jeder Titel spielt dann seine
  erste Spur in dieser Sprache.
* **Ton der ausgewählten Spur**, unter der Tabelle: was die Disc mit dem Ton der ausgewählten Spur
  macht (siehe unten).

Ein Video ohne Ton erhält eine stumme Spur: Jeder Blu-ray-Titel braucht eine. Eine Disc enthält höchstens
32 Tonspuren pro Titel: Angehakte Spuren nach der zweiunddreißigsten werden weggelassen.

#### Der Ton einer Spur: umgewandelt oder das Original

Standardmäßig tut BDStyler, was es immer getan hat: Eine Dolby-Digital-Spur (AC-3), die den Regeln
folgt, wird unverändert kopiert, und jeder andere Ton (DTS, TrueHD, FLAC, AAC …) wird **in AC-3
umgewandelt**, ab sechs Kanälen in 5.1, darunter in Stereo. Die Einstellung **AC-3-Bitrate** im
[Fenster Disc kompilieren](09-making-the-disc.md#kodierung) legt fest, wie viel Platz diese Umwandlung
braucht. Bei einer Disc, die Sie schon erstellt haben, ändert sich nichts.

Die Liste **Ton der ausgewählten Spur** hat zwei Einträge:

* **Bei Bedarf in AC-3 umgewandelt** (die Vorgabe): das oben Beschriebene.
* **Originalton (experimentell)**: BDStyler behält den Ton so, wie ihn die Datei hat, soweit das
  Blu-ray-Format es erlaubt:
  * eine **DTS**-Spur (DTS, DTS-ES, DTS-HD High Resolution, DTS-HD Master Audio) wird unverändert
    **kopiert**;
  * eine **TrueHD**-Spur (Dolby Atmos eingeschlossen) wird unverändert **kopiert**, mit einem
    **AC-3-Kern**, den BDStyler aus ihr erzeugt und hinzufügt: Player und Verstärker, die kein TrueHD lesen,
    spielen diesen Kern ab;
  * eine andere **verlustfreie** Spur (FLAC, ALAC, PCM) wird als **LPCM** geschrieben, der unkomprimierte
    Ton der Blu-ray, mit den Kanälen, der Abtastrate und der Tiefe (16 oder 24 Bit) der Datei;
  * eine Dolby-Digital-Spur bleibt kopiert, wie es standardmäßig der Fall ist.

  Ein Ton, den das Blu-ray-Format nicht unverändert tragen kann (Mono, 44,1 kHz, E-AC-3, AAC, eine
  7.1-LPCM-Spur mit 24 Bit, eine DTS-Express- oder DTS-96/24-Spur …), wird trotzdem in AC-3 umgewandelt.
  Der Grund steht in Orange unter der Liste und im Tooltip der Zelle **Disc** der Spur. Auf einer
  [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell) (AVCHD, seit 2.6.0) wird auch eine
  DTS-Spur in AC-3 umgewandelt, und eine verlustfreie Spur wird als LPCM mit höchstens 48 kHz geschrieben.

**Diese Wahl ist experimentell.** Erst ein Blu-ray-Player hat eine damit erstellte Disc abgespielt (ein
Panasonic DP-UB150, mit einer DTS-5.1- und einer LPCM-5.1-Spur, der Ton ging an einen Fernseher), und
DTS-HD Master Audio ließ sich dort, wo BDStyler gebaut wird, nicht einmal ausprobieren; das Kopieren von
TrueHD wurde auf keinem Player getestet. Erstellen Sie zuerst eine **wiederbeschreibbare Disc** oder einen Ordner und spielen Sie sie auf Ihrem
eigenen Player ab, bevor Sie eine Disc brennen, die Sie behalten wollen. Drei Dinge sind zu wissen:

* **Diese Spuren brauchen viel Platz.** Eine DTS-Spur braucht 1,5 Mbit/s, eine 5.1-LPCM-Spur mit 24 Bit
  und 48 kHz etwa 7 Mbit/s, eine DTS-HD-Master-Audio-Spur bis zu 24,5 Mbit/s und eine TrueHD-Spur mit ihrem
  Kern bis zu etwa 20,5 Mbit/s. Was ein Ton braucht, hat das Bild nicht: Der Film wird mit einer niedrigeren
  Rate kodiert, und BDStyler warnt Sie, wenn das Bild unter die Untergrenze für ein gutes Ergebnis fällt. Der
  Platz einer DTS-HD-Master-Audio- oder TrueHD-Spur wird nach oben geschätzt, sodass die Größenanzeige bei einer
  Disc, die passen würde, **passt nicht** sagen kann.
* **Ein kopierter Ton wird nicht mit Stille aufgefüllt.** Ein kodierter Ton wird auf die Länge des Films
  gekürzt oder aufgefüllt; eine Kopie wird nicht angefasst. Ist der Ton kürzer als das Bild, endet er
  vor dem Ende.
* Die Spalte **Disc** sagt es in wenigen Worten, weil der Bereich schmal ist: *1 · DTS-HD MA* bei
  einer DTS-Kopie, *3 · LPCM 5.1* bei einem verlustfreien Ton, der als LPCM geschrieben wird. Was die
  Zelle weglässt (die Anordnung einer DTS-Spur, die Tiefe und die Rate einer LPCM-Spur), steht in ihrem
  **Tooltip**: Zeigen Sie mit der Maus auf die Zelle.

Die Wahl gilt Spur für Spur, und **Rückgängig** nimmt sie wie jede andere Änderung zurück. Sie wird im
Projekt gespeichert, und **Erneut analysieren** behält sie, solange die Spuren des Titels noch in der
Datei sind.

#### Die Lautstärke der Disc

Seit 1.3.0 hat das [Fenster Disc kompilieren](09-making-the-disc.md#kodierung) ein Kästchen, **Lautstärke
normalisieren (EBU R128, -23 LUFS)**, standardmäßig aus. Ist es angehakt, wird jeder Ton, den BDStyler
**kodiert** (die umgewandelten Spuren Ihrer Filme und die Musik der Menüs), auf denselben Pegel gebracht,
-23 LUFS, den Pegel, den EBU R128 für eine Sendung empfiehlt. **LUFS** ist eine Einheit der Lautheit: wie
laut ein Ton wirkt, was ein Spitzenpegelmesser nicht sagt. Was das Kästchen mit der Tabelle der Spuren
macht:

* Eine Spur, die in AC-3 **umgewandelt** wird, wird wie die Musik der Menüs normalisiert: In der Tabelle
  ändert sich für sie nichts.
* Eine Dolby-Digital-Spur (AC-3), die den Regeln folgt, würde unverändert **kopiert**, und eine Kopie lässt
  sich nicht anpassen: Bei angehaktem Kästchen wird sie **erneut kodiert**, und ihre Zelle **Disc**
  nennt den Ton, der sie wird („AC-3 5.1“), wo „kopiert“ stand. Der Tooltip der Zelle sagt, warum, und die
  Prüfungen nennen die Spur, die Rate, mit der sie kodiert wird, und den geringen Qualitätsverlust.
* Ein Ton, der **unverändert behalten** wird (der Originalton einer Spur, experimentell: eine DTS- oder TrueHD-Spur oder
  eine verlustfreie, die als LPCM geschrieben wird; eine Dolby-Digital-Spur, die Sie behalten wollten),
  wird **nie angefasst**: Er bleibt auf dem Pegel seiner Datei, die Disc ist für ihn also nicht
  einheitlich. Der Tooltip seiner Zelle und die Prüfungen sagen das.

Was BDStyler erst wissen kann, wenn es einen Ton gemessen hat (zu leise oder mit zu scharfen Spitzen, um den
Pegel zu erreichen, oder stumm und nicht messbar), wird **während der Kompilierung** gemeldet, unter den
Warnungen in ihrem Protokoll, nicht in den Prüfungen davor; ein Ton, der sich nicht messen lässt,
bekommt keine Verstärkung, und eine AC-3-Spur, die das Kästchen erneut kodiert, bleibt erneut kodiert.

Der Pegel wurde per Softwaremessung geprüft, auf etwa 1 LU genau, und wurde **noch nicht auf einem Player
ausprobiert**. [Einzelheiten](../../advanced-guide/02-video-and-audio.md#loudness-normalization) (auf
Englisch).

### Untertitel

Die Tabelle listet die Untertitel, die das Video enthält, und die Untertiteldateien, die Sie hinzufügen.

* **Hinzufügen…** fügt Untertiteldateien hinzu: SRT-, ASS-, SSA- (SubStation Alpha) und WebVTT-Dateien,
  erkannt am Ende ihres Namens (`.srt`, `.ass`, `.ssa`, `.vtt`, auch in Großbuchstaben). Ihre Sprache wird
  aus dem Namen erraten: `film.de.srt` ist Deutsch, `film.en.vtt` Englisch. Prüfen Sie sie in der Spalte
  **Sprache**. Aus einer ASS- oder SSA-Datei behält BDStyler den Text, kursiv, fett und unterstrichen und ob
  eine Zeile oben, in der Mitte oder unten steht; die Farben, Schriften und Positionen der Datei werden
  nicht gezeichnet, und die Kompilierung sagt das, es sei denn, Sie haken für die Spur **Stile behalten
  (experimentell)** an (siehe unten). Die Ebenen der Datei werden nicht gezeichnet, bis auf einen Fall:
  Eine Zeile, die eine Zeile einer höheren Ebene wiederholt (derselbe Text und dieselben Zeiten, die Kopie,
  die einem Text seinen Schatten gibt), wird einmal gezeigt. Eine WebVTT-Datei behält ebenfalls Text,
  kursiv, fett und unterstrichen, und jede Zeile steht unten: Ihre Einstellungen `line`, `position` und
  `align` werden nicht gelesen.
* **Entfernen** entfernt die ausgewählte Untertiteldatei (Spuren aus dem Video selbst werden stattdessen
  abgewählt).
* Die Kästchen, **Sprache**, **Disc** und die Pfeile funktionieren wie bei den Tonspuren. Eine
  Disc enthält höchstens 32 Untertitelspuren pro Titel.
* **Beim Start**: eine Spur, die schon zu Beginn des Titels angezeigt wird, etwa deutsche Untertitel zu
  einem englischen Film. Ohne sie startet der Titel ohne Untertitel, und der Zuschauer schaltet sie mit
  der Fernbedienung oder einer Menüschaltfläche ein.

Den Text der Untertitel zeichnet BDStyler als Bilder, die Form, die Blu-ray-Player brauchen. Ihre Größe
(klein, normal oder groß) und ihre Farbe (weiß oder gelb) wählen Sie für die ganze Disc im Fenster **Disc
kompilieren**, ebenso ihre Kontur, ihren Rand, einen Kasten hinter ihnen (experimentell) und ihre Schrift.
Kursiv und fett bleiben erhalten, und eine Zeile kann oben im Bild stehen.

Eine Spur kann auch ein **eigenes Aussehen** haben (seit 1.5.0): Wählen Sie sie in der Tabelle aus, und
unter der Tabelle hat **Einstellungen der ausgewählten Spur** zwei Listen, **Farbe** und **Größe**, deren
erster Eintrag, **Wie die Disc**, der ist, den jede Spur hat, bis man ihr einen anderen gibt. Jede Wahl ist
ein Schritt für **Strg+Z**, und die Spalte **Disc** sagt es unter der Nummer der Spur (*2 ·
gerendert / gelb, groß*). Gedacht ist es für einen Film mit zum Beispiel gelben Untertiteln für eine Sprache
und weißen für eine andere. Nur eine Spur, die BDStyler aus einem Text zeichnet (eine Untertiteldatei, eine
Textspur des Videos), kann eines haben: Eine PGS-Spur, die aus einem Blu-ray-Video kopiert wurde, und eine
Bildspur, die aus einer DVD oder einer Fernsehaufnahme umgewandelt wurde (siehe unten), behalten die Bilder,
die sie haben, und die Liste sagt das. Die Kontur, der Rand, der Kasten und die Schrift bleiben die der Disc.
Wie der Rest des Aussehens wurde das noch nicht auf einem Player ausprobiert.

Eine Spur, die nicht zum Bild passt, lässt sich zeitlich verschieben (seit 1.5.0): Unter derselben
Überschrift verschiebt **Verschiebung** die ganze Spur, in Millisekunden. Eine positive Zahl verzögert die
Untertitel, eine negative zieht sie vor; die Pfeile ändern sie um 100 ms, und jede ganze Zahl bis zu einer
Stunde in beide Richtungen kann eingegeben werden. Es gilt für jede Spur, die auf die Disc kommt, auch für
eine aus dem Video kopierte PGS-Spur (ihre Bildschirme werden verschoben, ihre Bilder nicht angefasst). Was
die Verschiebung vor den Anfang des Videos oder hinter sein Ende schiebt, wird nicht gebrannt, und die
Kompilierung sagt, wie viele Bildschirme das sind: Ein Textuntertitel, der nur zum Teil vor dem Anfang
liegt, beginnt am Anfang, während ein kopierter PGS-Bildschirm, der davor beginnen würde, ganz
weggelassen wird. Ein Bildschirm, dem die Verschiebung weniger als 0,2 s im Video lässt, wird nicht gezeigt,
wie bei jedem Untertitel. Die Spalte **Disc** sagt sie nicht (ihr Tooltip schon). Jede Änderung ist
ein Schritt für **Strg+Z**, und aufeinanderfolgende Änderungen derselben Spur bilden einen. Die
Verschiebung wurde noch nicht auf einem Player ausprobiert.

**Erzwungene Spur (experimentell, seit 1.5.0).** Unter der Verschiebung markiert das Kästchen **Erzwungene
Spur (experimentell)** jeden Untertitel der Spur als *erzwungenen* Untertitel, die Art, die auch dann
gezeigt werden soll, wenn der Zuschauer die Untertitel ausgeschaltet hat, etwa die Zeilen in einer
Fremdsprache in einem Film. BDStyler hakt es für Sie an, wenn eine Text- oder eine Bildspur (DVD,
Fernsehaufnahme) des Videos als erzwungen markiert ist und wenn eine Untertiteldatei hinzugefügt wird, deren
Name das Wort **forced** nach ihrem Titel trägt (`film.forced.de.srt`, `film.de.forced.srt`,
`film.forced.pt-BR.srt`: `The.Forced.Hand.de.srt` ist nicht erzwungen, *Forced* gehört zu seinem Titel). Es
wird nicht angeboten für eine PGS-Spur, die aus einem Blu-ray-Video kopiert wurde und die Kennzeichen
behält, die sie hat; der Bereich sagt das, und die Kompilierung auch. Jede Änderung ist ein Schritt für
**Strg+Z**. **Kein Player wurde damit ausprobiert, und BDStyler weiß nicht, ob einer eine erzwungene Spur
zeigt, während die Untertitel aus sind**: Das hängt von der Untertitelspur ab, die der Player ausgewählt
lässt, was BDStyler nicht wählt, und nur eine Spur, die unter **Beim Start** gewählt wurde, wird sicher
gezeigt ([Kompatibilität und Grenzen](../../advanced-guide/10-compatibility-and-limits.md), auf Englisch).

**Die Stile einer ASS- oder SSA-Spur behalten (experimentell, seit 1.5.0).** Unter dem Kästchen für erzwungene
Spuren ist **Stile behalten (experimentell)** für eine Spur aus einer ASS- oder SSA-Datei oder aus einer ASS-
oder SSA-Spur des Videos: Sie wird **in den Farben und an den Stellen gezeichnet, die ihr Skript sagt**,
statt im Aussehen der Disc. Behalten werden: die Farbe jedes Stils und jedes Farbbefehls im Text (mehrere
Farben in einer Zeile funktionieren), die Ausrichtung, die Ränder und die `\pos`-Punkte, von der Größe des
Bildes des Skripts auf das Bild der Disc umgerechnet (1920 × 1080 oder 1280 × 720); ein Text kommt dem Rand
nie näher als die Ränder der Disc (der Titelsicherheitsbereich und, mit einem Kasten, dessen Innenabstand).
Die Buchstaben sind deckend, die Kontur bleibt schwarz (schwarze oder sehr dunkle Buchstaben gehen darin
verloren), und die Liste **Farbe** ist für die Spur deaktiviert, mit einem Satz, der sagt, warum (ihre
Liste **Größe** zählt weiterhin). Nicht behalten werden: Transparenz, die Farben von Kontur und Schatten,
Schriften und Größen, Bewegungen, Überblendungen, Karaoke, Zeichnungen, Drehung und Skalierung. Eine Zeile
oben und eine unten, die zusammen gezeigt werden, werden als ein Bild gezeichnet; Zeilen derselben
Ausrichtung, die das Skript wirklich auseinanderlegt, werden übereinander gezeichnet, wenn sie sich treffen
(ein ASS-Player würde sie auseinanderschieben). Die Kompilierung sagt, was behalten wird und was nicht,
einmal für jeden Film; eine Spur, die nicht ASS oder SSA ist, hat nichts zu behalten (das Kästchen ist
deaktiviert). Jede Änderung ist ein Schritt für **Strg+Z**. **Kein Player wurde damit ausprobiert** (die
Bilder nutzen für jeden Bildschirm eine eigene Palette, bis zu 254 Farben), und eine Spur, die es nicht
verlangt, wird wie zuvor geschrieben
([Handbuch für Fortgeschrittene, Untertitel](../../advanced-guide/03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental),
auf Englisch).

**Bild-Untertitel von DVDs und Fernsehaufnahmen (experimentell, seit 1.5.0).** Ein Video, das von einer DVD
stammt (seine Untertitel sind Bilder, die *VobSub* der Matroska-Dateien und der DVD-Dateien) oder von einer
Fernsehaufnahme (die *DVB*-Untertitel), hat Spuren, die BDStyler beim Kompilieren der Disc **ins
Blu-ray-Format umwandelt**: Sie werden wie die anderen angehakt, und die Spalte **Disc** sagt *3 ·
umgewandelt*. Die Bilder werden auf das Bild des Videos skaliert, sodass sie dort bleiben, wo sie waren, und
behalten ihre Farben. Das ist **experimentell**: Kein Player hat eine solche Spur abgespielt (Bilder, die von
480 oder 576 Zeilen hochskaliert sind und mehrere Farben haben, sind größer als die Bilder eines Textes), und
die Umwandlung von BDStyler wurde an Streams ausprobiert, die von den eigenen Encodern von ffmpeg erzeugt
wurden, **nicht an echten DVDs oder Aufnahmen**, die abweichen können (erzwungene Subpictures, mehrere
Regionen, Subpictures ohne Ende). Die Kompilierung liest das Video dafür ein weiteres Mal, was bei einer
großen Datei länger dauert.
[Einzelheiten](../../advanced-guide/03-subtitles.md#picture-subtitles-dvd-dvb) (auf Englisch).

Manche Untertitel können nicht auf die Disc: die XSUB-Untertitel von DivX-Dateien, jedes andere Bildformat,
eine Datei, die keine Untertiteldatei ist (SRT, ASS, SSA oder WebVTT), und Blu-ray-Untertitel für eine andere
Bildgröße. Die Tabelle markiert sie mit **ignoriert**, und ihr Tooltip sagt, warum.

## Gut zu wissen

* **Bildgröße**: Jeder Titel ist in Full HD, 1920 × 1080, es sei denn, Sie wählen mit **Videoformat** im
  Fenster **Disc kompilieren** eine **720p**-Disc (1280 × 720, siehe unten). Ein kleineres Video wird
  vergrößert, ein größeres (4K) verkleinert, und ein Video, das nicht das Format 16:9 hat, erhält
  schwarze Balken, ohne verzerrt zu werden.
* **Bildrate**: Eine BDStyler-Disc hat eine Bildrate für alle ihre Titel, 23,976 Bilder pro Sekunde (die
  Bildrate des Kinos), es sei denn, Sie wählen mit **Bildrate** im Fenster **Disc kompilieren** 25 oder
  29,97 ([Die Disc erstellen](09-making-the-disc.md#kodierung)); das Fenster schlägt auch die Bildrate
  vor, die zu Ihren Videos passt. Eine Ausnahme: Ein 1080p-Video mit 50 oder 59,94, dessen Kopie auf eine Blu-ray
  erzwungen wird, außerhalb der Norm, behält seine eigene Bildrate (siehe [Wiedergabe](#wiedergabe)). Auf einer
  **720p**-Disc sind die Bildraten stattdessen 23,976, 50 und
  59,94 (siehe unten). Videos mit einer anderen Bildrate (die meisten Telefone und Kameras filmen mit 25,
  30, 50 oder 60 Bildern pro Sekunde) werden umgewandelt: Bilder werden wiederholt oder ausgelassen, was
  manche Bewegungen etwas ruckeln lassen kann. Die Geschwindigkeit ändert sich nicht, und der Ton, die
  Kapitel und die Untertitel bleiben an ihrem Platz. Die Prüfungen des Fensters melden das für jeden
  Titel, mit dem, was verloren geht (zum Beispiel „Bilder werden mit 1 pro Sekunde weggelassen
  (jedes 24.)“ bei einem Video mit 25 Bildern pro Sekunde auf einer 23,976-Disc), ebenso
  der Bericht des Titels (**Bildrate: …**, direkt unter der Zeile des Videos). Ein Video mit genau
  doppelter Bildrate wie die Disc (50 auf einer 25-Disc, 60 auf einer 29,97-Disc) verliert einfach jedes
  zweite Bild, gleichmäßig (wurde seine Analyse von einer Version vor 1.3.0 gemacht, sagen die Prüfungen
  stattdessen, dass die Wahl dem Konverter überlassen bleibt und ungleichmäßig sein kann, und bitten Sie,
  **Erneut analysieren** zu verwenden). Das
  [Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc)
  (auf Englisch) hat die Einzelheiten.
* **720p-Discs (experimentell)**: **Videoformat** im Fenster **Disc kompilieren**
  ([Die Disc erstellen](09-making-the-disc.md#kodierung)) kann die Disc zu 1280 × 720 machen, progressiv,
  mit 23,976, 50 oder 59,94 Bildern pro Sekunde. **Ein Player hat eine solche Disc teilweise abgespielt, nur mit 50 Bildern pro
  Sekunde** (die Disc startete und der Film lief mit seinen Untertiteln, mehr wurde nicht geprüft); 23,976
  und 59,94 sind **noch auf keinem Player ausprobiert**: Behalten Sie 1080 für eine Disc, auf die es
  ankommt. Ihre Videos werden auf 1280 × 720
  skaliert, und ein Video mit 25 oder 29,97 läuft mit 50 oder 59,94, wobei jedes Bild doppelt gezeigt
  wird, sodass nichts ausgelassen wird. Auf einer solchen Disc gibt es kein natives 1080i, und ein Video
  lässt sich nur dann ohne Neukodierung kopieren, wenn es schon 1280 × 720 hat, progressiv, mit der
  Bildrate der Disc ([Ohne Neukodierung kopieren](#wiedergabe), ebenfalls experimentell). Die Wahl des
  Formats wandelt auch die **Menüs** um (siehe [Menüs](06-menus.md)). Das
  [Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental)
  (auf Englisch) hat die Einzelheiten.
* **Interlaced-Videos** (Zeilensprung: alte Camcorder, Fernsehaufnahmen): Sie werden beim Umwandeln
  deinterlaced, wenn die Analyse sie erkennt; die Wahl **Deinterlacing** des Titels ([oben](#wiedergabe))
  kann das ausschalten oder erzwingen. Ein Projekt, das vor BDStyler 1.3.0 erstellt wurde und ein solches
  Video enthält, sieht jetzt anders aus (ohne die Kämme): Wählen Sie **Kein Deinterlacing**, um das alte
  Bild zurückzubekommen. Das
  [Handbuch für Fortgeschrittene](../../advanced-guide/02-video-and-audio.md#interlaced-videos)
  (auf Englisch) nennt die Einzelheiten.
* **Qualität**: Die Umwandlung erhält die Qualität des Videos so gut wie möglich; hinzufügen kann sie
  keine.

Weiter: [Menüs](06-menus.md).
