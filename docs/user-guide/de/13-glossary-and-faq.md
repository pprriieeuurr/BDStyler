# 13. Glossar und Fragen

## Glossar

* **16:9**: das Format eines Breitbilds, 16 Einheiten breit und 9 hoch. Blu-ray-Menüs und -Videos sind
  16:9 (1920 × 1080 Pixel).
* **AC-3** (Dolby Digital): das Tonformat, das BDStyler den umgewandelten Tonspuren gibt, von jedem
  Blu-ray-Player gelesen, in Stereo oder 5.1.
* **Aktion**: was eine Schaltfläche tut, wenn der Zuschauer sie bestätigt: einen Titel abspielen, ein
  Menü zeigen, eine Tonspur wählen …
* **Aktiviert**: das Aussehen einer Schaltfläche in dem Moment, in dem **OK** gedrückt wird.
* **Analyse**: was BDStyler über ein Video erfährt, wenn es hinzugefügt wird: Länge, Bild, Ton,
  Untertitel, Kapitel. Angezeigt durch ✓, ↻, ✗, ? oder ○.
* **Ausgewählt**: das Aussehen der Schaltfläche, die die Pfeiltasten hervorgehoben haben.
* **BD-25**, **BD-50**: leere Blu-ray-Discs mit 25 GB (eine Schicht) und 50 GB (zwei Schichten).
* **BD-R**: eine einmal beschreibbare Blu-ray. **BD-RE**: eine, die gelöscht und neu beschrieben werden
  kann.
* **BDMV**: der Ordner, der eine Blu-ray-Disc enthält: ihre Videos, Menüs und Wiedergabelisten.
* **Bildrate**: die Zahl der Bilder pro Sekunde eines Videos. Eine BDStyler-Disc läuft mit 23,976.
* **Brennen**: ein ISO-Abbild auf eine leere Disc schreiben. **Brenner**: das Laufwerk, das das tut.
* **CRF**: die Einstellung der Videoqualität: 19 für **Standardqualität**, 17 für **Hohe Qualität**.
  Niedriger ist feiner und größer.
* **Diagnose**: die Prüfung einer fertigen Disc durch Prüfungen, die nicht davon abhängen, wie sie
  geschrieben wurde.
* **Disc-Ordner**: der Ordner, in den die Kompilierung die Disc schreibt (`BDMV` und `CERTIFICATE`).
* **Entwurfsmodus**: eine schnelle Kompilierung, die nicht den Blu-ray-Regeln folgt, nur für Versuche.
* **Farbvariante**: einer der drei Farbsätze einer Vorlage.
* **ffmpeg**, **ffprobe**: die freien Programme, mit denen BDStyler Videos liest und umwandelt.
* **Full HD**: ein Bild mit 1920 × 1080 Pixeln.
* **H.264**: das Videoformat der Discs, die BDStyler erstellt, umgewandelt mit x264.
* **Hauptmenü**: das Menü, das beim Start der Disc erscheint und wenn der Zuschauer **Top Menu** drückt.
* **Interlaced** (Zeilensprung): eine alte Art zu filmen, in Halbbildern, von alten Camcordern und im
  Fernsehen verwendet.
* **ISO-Abbild**: eine einzige Datei, die eine ganze Disc enthält, bereit zum Brennen.
* **Kapitel**: eine Stelle in einem Titel, zu der der Zuschauer springen kann.
* **Kompilieren**: die Disc auf der Festplatte erstellen: die Videos umwandeln, die Menüs und Untertitel
  zeichnen, den Disc-Ordner und das ISO-Abbild schreiben.
* **libbluray**: eine freie Bibliothek, die Blu-ray-Discs liest, verwendet von VLC und von der Diagnose
  von BDStyler.
* **Menü**: ein Bildschirm der Disc mit Schaltflächen.
* **Navigation**: zu welcher Schaltfläche jede Pfeiltaste der Fernbedienung führt.
* **PGS**: das Bildformat der Blu-ray-Untertitel. BDStyler zeichnet Text-Untertitel in PGS.
* **Platzhalter**: ein Titel einer Vorlage, der auf sein Video wartet.
* **Projekt**: Ihre Arbeit in BDStyler, in einer `.bdstyler`-Datei gespeichert.
* **Schaltfläche**: ein Element eines Menüs, das der Zuschauer hervorheben und bestätigen kann.
* **Sicherheitsbereiche**: die Teile des Bildes, die jeder Fernseher zeigt; ihre Ränder können
  abgeschnitten werden.
* **Simulation**: der Modus des Editors, der sich wie ein Player verhält, die Tastatur dient als
  Fernbedienung.
* **SRT**: das verbreitetste Format für Untertiteldateien, eine Textdatei mit Zeitangaben.
* **Standardschaltfläche**: die Schaltfläche, die hervorgehoben ist, wenn ein Menü erscheint.
* **Titel**: ein Video der Disc.
* **Tonspur**: eine Tonspur eines Titels (eine Sprache, ein Kommentar).
* **Top Menu**: die Taste der Fernbedienung, die das Hauptmenü zurückholt.
* **UDF**: das Dateisystem von Blu-ray-Discs (Version 2.50), das im ISO-Abbild steckt.
* **Untertitelspur**: ein Satz Untertitel eines Titels.
* **Volumename**: der Name der Disc, den ein Computer anzeigt, wenn die Disc eingelegt wird.
* **Vorlage**: ein fertiges Projekt: bereits gestaltete Menüs, Schaltflächen, die schon mit
  Platzhaltern verknüpft sind.

## Fragen

### Kann BDStyler eine DVD erstellen?

Nein: nur Blu-rays. Ein DVD-Player kann keine Blu-ray abspielen.

### Ist BDStyler kostenlos?

Ja. Es ist freie Software unter der GNU General Public License (Version 3 oder später): Sie dürfen es
verwenden, weitergeben und ändern. Es zeigt nie Werbung und sendet nie etwas über das Netzwerk.

### Läuft meine Disc auf jedem Blu-ray-Player?

Das ist das Ziel, kann aber noch nicht versprochen werden: Bisher hat nur ein Player (ein LG BD350) die
Discs von BDStyler abgespielt. Die Discs folgen den Blu-ray-Regeln und werden von unabhängiger Software
geprüft. Probieren Sie eine Disc auf Ihrem Player aus, bevor Sie viele brennen, und melden Sie, was Sie
sehen.

### Wie viel Video passt auf eine Disc?

Das hängt von den Videos ab. Mit **Standardqualität** schätzt BDStyler die Größe vor dem Kompilieren und
misst sie am Ende. Mit **An die Disc angepasst** passt sich die Qualität an, damit alles passt, und die
Prüfungen warnen Sie, wenn das Bild darunter leiden würde.

### Kann ich mehrere Filme auf eine Disc bringen?

Ja: Jeder Film ist ein Titel. Erstellen Sie ein Menü mit einer Schaltfläche für jeden, oder beginnen Sie
mit der Vorlage **Film und Extras**.

### Kann ich eine Disc erstellen, die den Film sofort startet, ohne Menü?

Ja: Beginnen Sie mit der Vorlage **Direkte Wiedergabe**. Der Film startet, sobald die Disc eingelegt ist,
und die Taste **Top Menu** zeigt sein Menü.

### Kann ich den Namen der Disc wählen?

In BDStyler 1.0 auf einem Computer heißt die Disc `BDSTYLER`, und die Oberfläche hat dafür noch keine
Einstellung. Der Android-Editor hat eine (**Datenträgerbezeichnung**), und das
[Handbuch für Fortgeschrittene](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(auf Englisch) erklärt, wie Sie ihn in der Projektdatei ändern.

### Kann ein Menü ein Video im Hintergrund zeigen?

Noch nicht: Ein Menü hat einen festen Hintergrund (eine Farbe oder ein Bild) und kann Musik spielen.

### Kann ich die Disc auf einem Computer ansehen?

VLC spielt die Videos eines Disc-Ordners, eines ISO-Abbilds oder einer gebrannten Disc ab, mit ihren
Tonspuren und Untertiteln; es beherrscht nicht jede Art von Blu-ray-Menü. Kommerzielle
Blu-ray-Wiedergabeprogramme zeigen die Menüs.

### Kann ich mein Projekt auf einen anderen Computer bringen?

Ja. Kopieren Sie den Ordner des Projekts mit seinen Videos (bewahren Sie die Videos im Ordner des
Projekts oder in Ordnern darin auf). Öffnen Sie das Projekt auf dem anderen Computer: Wird eine Datei
nicht gefunden, bietet BDStyler an, in einem Ordner danach zu suchen.

### Braucht BDStyler eine Internetverbindung?

Nein. Die Befehle der Registerkarte **Hilfe** öffnen Seiten in Ihrem Browser, das ist alles.

### Meine Videos sind in 4K oder haben 60 Bilder pro Sekunde: Kann ich sie verwenden?

Ja: Sie werden in Full HD mit 23,976 Bildern pro Sekunde umgewandelt. Das Bild bleibt scharf; schnelle
Bewegungen können etwas weniger flüssig wirken als im Original.

Zurück zum [Inhalt](README.md).
