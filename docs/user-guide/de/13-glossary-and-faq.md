# 13. Glossar und Fragen

## Glossar

* **16:9**: das Format eines Breitbilds, 16 Einheiten breit und 9 hoch. Blu-ray-Menüs und -Videos sind
  16:9 (1920 × 1080 Pixel).
* **720p**: ein Bild mit 1280 × 720 Pixeln, ganz gezeigt (nicht in Halbbildern). BDStyler kann eine Disc
  in diesem Format erstellen, als Experiment: Eine 720p-Disc wurde **teilweise auf einem Player abgespielt**,
  nur mit 50 Bildern pro Sekunde. Siehe [Die Disc erstellen](09-making-the-disc.md#kodierung).
* **AC-3** (Dolby Digital): das Tonformat, das BDStyler den umgewandelten Tonspuren gibt, von jedem
  Blu-ray-Player gelesen, in Stereo oder 5.1.
* **AC-3-Bitrate**: wie viel Platz eine umgewandelte Tonspur auf der Disc einnimmt, in Kilobit pro
  Sekunde (kbit/s). **Automatisch** sind 192 kbit/s in Stereo und 448 kbit/s in 5.1; im Fenster **Disc
  kompilieren** können Sie 192 bis 640 kbit/s wählen. Siehe [Die Disc erstellen](09-making-the-disc.md#kodierung).
* **Aktion**: was eine Schaltfläche tut, wenn der Zuschauer sie bestätigt: einen Titel abspielen, ein
  Menü zeigen, eine Tonspur wählen …
* **Aktiviert**: das Aussehen einer Schaltfläche in dem Moment, in dem **OK** gedrückt wird.
* **Analyse**: was BDStyler über ein Video erfährt, wenn es hinzugefügt wird: Länge, Bild, Ton,
  Untertitel, Kapitel. Angezeigt durch einen farbigen Punkt im linken Bereich und durch ✓, ↻, ⚠, ✗, ? oder ○
  auf der Registerkarte **Titel**.
* **ASS, SSA** (SubStation Alpha): ein Format für Untertiteldateien mit Stilen, Farben und Positionen;
  BDStyler behält den Text, kursiv, fett, unterstrichen und den Platz einer Zeile oben, in der Mitte oder
  unten.
* **Ausgewählt**: das Aussehen der Schaltfläche, die die Pfeiltasten hervorgehoben haben.
* **AVCHD**: ein Format für Discs in hoher Auflösung, das auf eine DVD passt, mit den Bildern und Menüs
  einer Blu-ray-Disc. BDStyler erstellt es, wenn die Disc eine DVD-5 oder eine DVD-9 ist (seit 2.6.0,
  experimentell). Es braucht einen Blu-ray-Player, der AVCHD-Discs liest; ein DVD-Player kann sie nicht
  abspielen. Siehe [AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell).
* **BD-25**, **BD-50**: leere Blu-ray-Discs mit 25 GB (eine Schicht) und 50 GB (zwei Schichten).
* **BD-R**: eine einmal beschreibbare Blu-ray. **BD-RE**: eine, die gelöscht und neu beschrieben werden
  kann.
* **BDMV**: der Ordner, der eine Blu-ray-Disc (oder eine AVCHD-Disc) enthält: ihre Videos, Menüs und
  Wiedergabelisten.
* **Bildrate**: die Zahl der Bilder pro Sekunde eines Videos. Eine BDStyler-Disc hat eine Bildrate, 23,976,
  es sei denn, Sie wählen im Fenster **Disc kompilieren** 25 oder 29,97; ein Video mit einer anderen
  Bildrate wird umgewandelt, außer der erzwungenen Kopie eines 1080p mit 50 oder 59,94 auf eine Blu-ray, außerhalb der Norm
  ([Videos und Titel](05-videos-and-titles.md#wiedergabe)). Siehe [Die Disc erstellen](09-making-the-disc.md#kodierung).
* **Brennen**: ein ISO-Abbild auf eine leere Disc schreiben. **Brenner**: das Laufwerk, das das tut.
* **CRF**: die Einstellung der Videoqualität: 19 für **Standardqualität**, 17 für **Hohe Qualität**.
  Niedriger ist feiner und größer.
* **Diagnose**: die Prüfung einer fertigen Disc durch Prüfungen, die nicht davon abhängen, wie sie
  geschrieben wurde.
* **Diashow**: ein Titel, der Fotos nacheinander zeigt, auf Wunsch mit Musik (experimentell). Siehe
  [Videos und Titel](05-videos-and-titles.md#foto-diashows-experimentell).
* **Disc überprüfen**: eine früher gebrannte Disc lesen und mit ihrem Abbild vergleichen, ohne etwas zu
  schreiben (siehe [Eine Disc überprüfen](10-burning.md#eine-disc-überprüfen)).
* **Disc-Ordner**: der Ordner, in den die Kompilierung die Disc schreibt (`BDMV` und `CERTIFICATE`).
* **DTS**: ein Tonformat der Kinos und der Blu-ray-Discs, in Videodateien oft in 5.1 zu finden. BDStyler
  wandelt es in AC-3 um, es sei denn, Sie bitten es, es zu kopieren ([Videos und
  Titel](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original), experimentell).
  **DTS-HD High Resolution** und **DTS-HD Master Audio** sind reichere Formen davon, die zweite
  verlustfrei.
* **DVD-5**, **DVD-9**: die zwei Größen von DVDs, für die BDStyler AVCHD-Discs erstellt, 4,7 GB (eine
  Schicht) und 8,5 GB (zwei Schichten). Beschreibbare DVDs werden einmal beschrieben (**DVD+R**, **DVD-R**,
  **DVD+R DL**) oder lassen sich löschen und neu beschreiben (**DVD+RW**, **DVD-RW**).
* **DVDStyler**: ein anderes freies Programm, das DVDs erstellt. BDStyler kann aus einem seiner Projekte,
  einer `.dvds`-Datei, eine Disc beginnen (experimentell): siehe [Ein DVDStyler-Projekt
  importieren](04-the-window.md#ein-dvdstyler-projekt-importieren-experimentell).
* **Entwurfsmodus**: eine schnelle Kompilierung, die nicht den Blu-ray-Regeln folgt, nur für Versuche.
* **Erzwungener Untertitel**: ein Untertitel, der auch dann gezeigt werden soll, wenn der Zuschauer die
  Untertitel ausgeschaltet hat (zum Beispiel die Zeilen in einer Fremdsprache in einem Film). BDStyler kann
  eine Spur als erzwungen markieren (experimentell): Jedes ihrer Bilder trägt dafür das Blu-ray-Kennzeichen.
  Ob ein Player sie bei ausgeschalteten Untertiteln zeigt, ist nicht bekannt.
* **Farbvariante**: einer der drei Farbsätze einer Vorlage.
* **ffmpeg**, **ffprobe**: die freien Programme, mit denen BDStyler Videos liest und umwandelt.
* **Full HD**: ein Bild mit 1920 × 1080 Pixeln.
* **Größenanzeige**: der Text mit Balken, in der Werkzeugleiste, der sagt, wie voll die Disc werden darf.
  Siehe [Die Größenanzeige](04-the-window.md#die-größenanzeige).
* **H.264**: das Videoformat der Discs, die BDStyler erstellt, umgewandelt mit x264.
* **Hauptmenü**: das Menü, das beim Start der Disc erscheint (außer ein Titel startet sie) und wenn der
  Zuschauer **Top Menu** drückt.
* **Hilfslinie**: eine Linie quer über ein Menü, die Sie aus einem Lineal ziehen, um Elemente auszurichten:
  Sie rasten daran ein. Sie ist nur eine Hilfe des Editors und wird nicht gebrannt. Siehe [Lineale und
  Hilfslinien](06-menus.md#lineale-und-hilfslinien).
* **Interlaced** (Zeilensprung): eine alte Art zu filmen, in Halbbildern, von alten Camcordern und im
  Fernsehen verwendet. Bewegte Kanten zeigen feine Streifen (einen „Kamm“), wenn die Halbbilder als
  ganze Bilder gezeigt werden. BDStyler führt bei einem solchen Video beim Umwandeln ein
  **Deinterlacing** durch: siehe [Videos und Titel](05-videos-and-titles.md#wiedergabe). Eine
  experimentelle Wahl schreibt stattdessen echtes 1080i, aus Halbbildern (aus dem Video behalten oder aus
  einem progressiven Video mit doppelt so hoher Bildrate wie die Disc gebildet; für die behaltenen
  teilweise auf einem Player abgespielt, für die gebildeten noch auf keinem Player ausprobiert).
* **ISO-Abbild**: eine einzige Datei, die eine ganze Disc enthält, bereit zum Brennen.
* **Kapitel**: eine Stelle in einem Titel, zu der der Zuschauer springen kann.
* **Kompilieren**: die Disc auf der Festplatte erstellen: die Videos umwandeln, die Menüs und Untertitel
  zeichnen, den Disc-Ordner und das ISO-Abbild schreiben.
* **Kopien**: die Zahl der Discs, die nacheinander von einem Abbild gebrannt werden, im Fenster **Disc
  brennen** (siehe [Mehrere Kopien brennen](10-burning.md#mehrere-kopien-brennen)).
* **Lautstärke normalisieren**: jeden Ton, den BDStyler kodiert, auf denselben Pegel bringen (-23 LUFS),
  damit die Lautstärke nicht von einem Titel oder Menü zum nächsten springt. Standardmäßig aus, seit
  1.3.0. Siehe [die Lautstärke der Disc](05-videos-and-titles.md#die-lautstärke-der-disc).
* **libbluray**: eine freie Bibliothek, die Blu-ray-Discs liest, verwendet von VLC und von der Diagnose
  von BDStyler.
* **LPCM**: der unkomprimierte Ton der Blu-ray. BDStyler kann einen verlustfreien Ton als LPCM schreiben,
  wenn Sie den Originalton einer Spur behalten (experimentell). Eine 5.1-LPCM-Spur mit 48 kHz und 24 Bit
  braucht etwa 7 Mbit/s.
* **LUFS**: die Einheit der Lautheit: wie laut ein Ton wirkt, so wie das Ohr ihn hört, was die Höhe seiner
  Spitzen nicht sagt. Das Kästchen **Lautstärke normalisieren** im Fenster **Disc kompilieren** bringt
  jeden Ton, den BDStyler kodiert, auf -23 LUFS (den Pegel, den EBU R128 für eine Sendung empfiehlt).
  Siehe [Die Disc erstellen](09-making-the-disc.md#kodierung).
* **Menü**: ein Bildschirm der Disc mit Schaltflächen.
* **Menüdauer**: wie lange der Clip eines Menüs mit Musik oder mit einem Video dauert, bevor der Player ihn
  neu startet (seit 2.8.0). Siehe [Die Dauer eines Menüs](06-menus.md#die-dauer-eines-menüs).
* **Navigation**: zu welcher Schaltfläche jede Pfeiltaste der Fernbedienung führt.
* **PGS**: das Bildformat der Blu-ray-Untertitel. BDStyler zeichnet Text-Untertitel in PGS und wandelt die
  Bild-Untertitel von DVDs und Fernsehaufnahmen darin um (experimentell).
* **Platzhalter**: ein Titel einer Vorlage, der auf sein Video wartet.
* **Pop-up-Menü**: ein Menü, das die **Pop-up**-Taste der Fernbedienung über einem laufenden Titel öffnet, um
  die Sprache, die Untertitel, das Kapitel oder das Video zu wechseln (experimentell). Siehe
  [Videos und Titel](05-videos-and-titles.md#pop-up-menü).
* **Projekt**: Ihre Arbeit in BDStyler, in einer `.bdstyler`-Datei gespeichert.
* **Rohling**: eine leere Disc, BD-R, BD-RE oder DVD
  (siehe [Welche Disc kaufen?](10-burning.md#welche-disc-kaufen)).
* **Schaltfläche**: ein Element eines Menüs, das der Zuschauer hervorheben und bestätigen kann.
* **Sicherheitsbereiche**: die Teile des Bildes, die jeder Fernseher zeigt; ihre Ränder können
  abgeschnitten werden.
* **Simulation**: der Modus des Editors, der sich wie ein Player verhält, die Tastatur dient als
  Fernbedienung.
* **SRT**: das verbreitetste Format für Untertiteldateien, eine Textdatei mit Zeitangaben.
* **Standardschaltfläche**: die Schaltfläche, die hervorgehoben ist, wenn ein Menü erscheint.
* **Stile behalten**: eine ASS- oder SSA-Untertitelspur (experimentell) in den Farben und an den Stellen
  zeichnen, die ihr Skript sagt, statt im Aussehen der Disc. Die Kontur bleibt schwarz, die Buchstaben sind
  deckend, und der Text kommt den Rändern nie näher als die Ränder der Disc. Siehe [Videos und
  Titel](05-videos-and-titles.md#untertitel).
* **Titel**: ein Video der Disc.
* **Titelreihe**: mehrere Titel, die eine Schaltfläche nacheinander abspielt. Siehe
  [Schaltflächen](07-buttons.md#titel-nacheinander-abspielen).
* **Tonspur**: eine der Tonfassungen eines Titels (eine Sprache, ein Kommentar).
* **Top Menu**: die Taste der Fernbedienung, die das Hauptmenü zurückholt.
* **UDF**: das Dateisystem von Blu-ray- und AVCHD-Discs (Version 2.50), das im ISO-Abbild steckt.
* **Untertitelspur**: ein Satz Untertitel eines Titels.
* **Verlustfrei**: ein Ton, der jedes Detail der Aufnahme behält, im Gegensatz zu einem **verlustbehafteten**
  wie AC-3 oder AAC, der weglässt, was das Ohr kaum bemerkt, um weniger Platz zu brauchen. TrueHD, FLAC und
  DTS-HD Master Audio sind verlustfrei. Ein verlustfreier Ton braucht viel mehr Platz.
* **Verschiebung (einer Untertitelspur)**: eine zeitliche Verschiebung der ganzen Spur, in Millisekunden,
  seit 1.5.0: Eine positive Zahl zeigt die Untertitel später, eine negative früher. Sie gilt für jede Art
  von Untertitelspur. Was sie aus dem Video hinausschiebt, wird nicht gebrannt, und das Protokoll sagt, wie
  viele. Noch auf keinem Player ausprobiert. Siehe [Videos und Titel](05-videos-and-titles.md#untertitel).
* **Videoformat**: die Größe der Bilder der Disc, ihrer Filme und ihrer Menüs: 1080 (Full HD, die Vorgabe)
  oder 720p (experimentell). Es wird im Fenster **Disc kompilieren** gewählt und im Projekt gespeichert.
* **Volumename**: der Name der Disc, den ein Computer anzeigt, wenn die Disc eingelegt wird.
* **Vorlage**: ein fertiges Projekt: bereits gestaltete Menüs, Schaltflächen, die schon mit
  Platzhaltern verknüpft sind.
* **WebVTT**: das Format der Untertiteldateien für Webvideos, eine Textdatei mit Zeitangaben; BDStyler
  behält den Text, kursiv, fett und unterstrichen.
* **Wiedergabe fortsetzen**: eine Aktion einer Schaltfläche, die das Video wieder aufnimmt, das der
  Zuschauer verlassen hat, um in die Menüs zu gehen (experimentell). Siehe
  [Schaltflächen](07-buttons.md#die-fortsetzen-schaltfläche-experimentell).

## Fragen

### Kann BDStyler eine DVD erstellen?

Keine DVD, die ein DVD-Player liest: Das Format DVD-Video erstellt BDStyler nicht. Seit 2.6.0 kann es eine
Disc in hoher Auflösung auf eine DVD bringen, im Format **AVCHD** (experimentell): Wählen Sie
**DVD-5 AVCHD** oder **DVD-9 AVCHD** bei **Disc** und brennen Sie dann das Abbild auf eine DVD. Eine solche
Disc braucht einen Blu-ray-Player, der AVCHD-Discs liest, und noch keiner wurde ausprobiert. Siehe
[AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell).

### Kann ich mein DVDStyler-Projekt übernehmen?

Ja, seit 2.11.0, als Experiment: **Datei › Öffnen › DVDStyler-Projekt importieren…** macht aus einer
`.dvds`-Datei ein BDStyler-Projekt und listet auf, was nicht unverändert übernommen werden konnte. Es wurde
noch nie mit einem Projekt ausprobiert, das DVDStyler selbst erstellt hat, prüfen Sie also alles, bevor Sie
brennen. Siehe [Ein DVDStyler-Projekt
importieren](04-the-window.md#ein-dvdstyler-projekt-importieren-experimentell).

### Ist BDStyler kostenlos?

Ja. Es ist freie Software unter der GNU General Public License (Version 3 oder später): Sie dürfen es
verwenden, weitergeben und ändern. Es zeigt nie Werbung und sendet nie etwas über das Netzwerk.

### Läuft meine Disc auf jedem Blu-ray-Player?

Das ist das Ziel, kann aber noch nicht versprochen werden: Bisher haben nur zwei Player (ein LG BD350 und
ein Panasonic DP-UB150) die Discs von BDStyler abgespielt. Die Discs folgen den Blu-ray-Regeln und werden von unabhängiger Software
geprüft. Probieren Sie eine Disc auf Ihrem Player aus, bevor Sie viele brennen, und melden Sie, was Sie
sehen. Eine AVCHD-Disc auf DVD wurde noch auf gar keinem Player ausprobiert.

### Wie viel Video passt auf eine Disc?

Das hängt von den Videos ab. Mit **Standardqualität** schätzt BDStyler die Größe vor dem Kompilieren und
misst sie am Ende; die **Größenanzeige** zeigt die Schätzung schon während der Arbeit. Mit **An die Disc
angepasst** passt sich die Qualität an, damit alles passt, und die Prüfungen warnen Sie, wenn das Bild
darunter leiden würde. Eine DVD fasst viel weniger: Bei der höchsten Rate einer AVCHD-Disc passen etwa
35 Minuten Video auf eine DVD-5. Auch ein Menü mit einem
[Video dahinter](06-menus.md#ein-video-hinter-einem-menü) belegt Platz.

### Warum ist die Größenanzeige schraffiert, bernsteinfarben oder ohne Größe?

* **Schraffiert** (und „≤“): Die Größe ist das Höchste, was die Disc belegen darf, denn BDStyler kann vor
  der Umwandlung nicht wissen, wie viel Platz ein Video mit gleichbleibender Qualität braucht. Es rechnet
  jeden Film mit der höchsten Rate, die Blu-ray erlaubt (16 Mbit/s auf einer DVD), die tatsächliche Disc ist
  also meist viel kleiner. Mit **An die Disc angepasst** ist der Balken voll ausgefüllt: Die Videos werden
  mit der Rate umgewandelt, die so berechnet wird, dass sie die Disc füllt.
* **Bernstein**: Die Größe liegt über 90 % der gewählten Disc oder ist größer, als die gewählte Disc
  fasst, aber kleiner, als eine zweischichtige Disc derselben Art (BD-50, DVD-9) fassen würde. Bisher wurde
  noch keine bis zur Kapazitätsgrenze gefüllte Disc gebrannt, lassen Sie also etwas Spielraum. Ein an eine
  Disc angepasstes Video, das sie füllt, belegt etwa 97 % von ihr, erscheint also bernsteinfarben: Das ist zu
  erwarten.
* **Rot**: Selbst eine zweischichtige Disc fasst es vielleicht nicht.
* **— anstelle der Größe**: Ein Video wurde nicht analysiert, die Musik eines Menüs hat keine bekannte
  Länge, oder das Projekt kann noch nicht kompiliert werden. Zeigen Sie mit der Maus auf die Anzeige: Ihr
  Tooltip sagt, was es ist.

[Die Größenanzeige](04-the-window.md#die-größenanzeige) sagt mehr.

### Kann ich mehrere Kopien derselben Disc brennen?

Ja: Stellen Sie **Kopien** im Fenster **Disc brennen** ein. BDStyler brennt eine Disc, wirft sie aus,
wartet, bis Sie die nächste leere einlegen, und brennt sie von selbst, bis zur verlangten Zahl. Es brennt
die Disc, die es gerade gebrannt hat, nicht versehentlich ein zweites Mal (eine wiederbeschreibbare Disc,
etwa eine BD-RE, die Sie herausnehmen und wieder einlegen, zählt als andere Disc: Legen Sie nicht dieselbe
wieder ein). Siehe [Mehrere Kopien brennen](10-burning.md#mehrere-kopien-brennen).

### Wie überprüfe ich eine Disc, die ich vor einiger Zeit gebrannt habe?

Öffnen Sie das Fenster **Disc brennen** mit demselben ISO-Abbild (**Datei › ISO-Abbild brennen**), legen
Sie die Disc in den Brenner und klicken Sie auf **Disc überprüfen**: Die Disc wird gelesen und mit dem
Abbild verglichen, und es wird nichts geschrieben. Eine aus einem Disc-Ordner ohne ISO-Abbild gebrannte
Disc lässt sich später nicht überprüfen. Siehe [Eine Disc überprüfen](10-burning.md#eine-disc-überprüfen).

### Kann ich mehrere Filme auf eine Disc bringen?

Ja: Jeder Film ist ein Titel. Erstellen Sie ein Menü mit einer Schaltfläche für jeden, oder beginnen Sie
mit der Vorlage **Film und Extras**.

### Kann eine Schaltfläche alle Folgen nacheinander abspielen?

Ja, seit 2.11.0: Geben Sie ihr die Aktion [**Titel nacheinander
abspielen**](07-buttons.md#titel-nacheinander-abspielen). Die Vorlagen **Serie**, **Hochzeit**, **Reise** und
**Baby** haben eine solche Schaltfläche. Sie wurde noch auf keinem Player ausprobiert.

### Kann ich eine Disc mit Fotos erstellen?

Ja, seit 2.11.0: Eine [Diashow](05-videos-and-titles.md#foto-diashows-experimentell) ist ein Titel, der Ihre
Fotos nacheinander zeigt, auf Wunsch mit Musik. Sie ist experimentell: noch nie auf einem Player
ausprobiert.

### Kann ich eine Disc erstellen, die den Film sofort startet, ohne Menü?

Ja: Beginnen Sie mit der Vorlage **Direkte Wiedergabe**, oder setzen Sie in einem beliebigen Projekt das
Häkchen **Beim Start der Disc abspielen** beim Film ([Videos und Titel](05-videos-and-titles.md#wiedergabe)).
Der Film startet, sobald die Disc eingelegt ist, und die Taste **Top Menu** zeigt das Hauptmenü.

### Kann ich eine Disc erstellen, die zuerst ein Intro spielt und dann das Menü zeigt?

Ja: Fügen Sie das Intro als Titel hinzu, wählen Sie es aus und setzen Sie auf der Registerkarte **Titel**
das Häkchen bei **Beim Start der Disc abspielen**. Die Disc spielt das Intro, sobald sie eingelegt ist,
und zeigt dann das Hauptmenü, denn das sagt **Am Ende** des Intros standardmäßig. Nur ein Titel startet
die Disc; ohne Häkchen startet die Disc wieder mit dem Hauptmenü. Die Fernbedienung ist während des
Intros nicht gesperrt, je nach Player kann der Zuschauer es also womöglich überspringen. Noch keine Disc,
die mit einem Titel startet, wurde auf einem Player ausprobiert.

### Kann ich den Namen der Disc wählen?

Auf einem Computer heißt die Disc `BDSTYLER` (**Datei › Informationen** zeigt es), und das Fenster hat dafür
noch keine Einstellung. Der Android-Editor hat eine (**Datenträgerbezeichnung**), und das
[Handbuch für Fortgeschrittene](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(auf Englisch) erklärt, wie Sie ihn in der Projektdatei ändern.

### Kann ein Menü ein Video im Hintergrund zeigen?

Ja, seit 2.8.0: Wählen Sie **Video in Schleife** als Hintergrund des Menüs. Das ist **experimentell und wurde
noch nie auf einem Player ausprobiert**. Der Ton des Videos wird nicht verwendet: Das Menü spielt nur seine
Musik. Ein solches Menü belegt Platz auf der Disc, und es zu erstellen dauert ein paar Minuten. Siehe
[Ein Video hinter einem Menü](06-menus.md#ein-video-hinter-einem-menü).

### Die Pop-up-Taste tut auf meinem Player nichts

* Die Taste wirkt nur, **während ein Titel läuft**, und nur bei einem Titel mit
  [Pop-up-Menü](05-videos-and-titles.md#pop-up-menü): Der linke Bereich schreibt **Pop-up-Menü** in seine
  Zeile. Das Menü braucht eine sichtbare Schaltfläche, und die Disc muss kompiliert worden sein, nachdem Sie
  das Menü erstellt haben.
* Probieren Sie die anderen Tasten. Viele Fernbedienungen haben eine Taste **Pop-up Menu**; andere haben eine
  einzige Taste für beide Menüs, **TOP MENU / POP-UP MENU**, die das Pop-up-Menü öffnet, während der Titel
  läuft.
* Lesen Sie die Prüfungen des Fensters **Disc kompilieren** noch einmal: Sie sagen, wenn das Menü keine
  sichtbare Schaltfläche hat und wenn ein Video in einer anderen Größe als der des Menüs kopiert wird (ein
  Player zeigt das Menü dann womöglich nicht).
* **Pop-up-Menüs sind experimentell**: Software liest sie auf den Discs von BDStyler zurück, und sie wurden
  **bisher auf sehr wenigen Playern ausprobiert**. Zeigt Ihrer nichts oder zeigt er das Menü schlecht, melden Sie
  es bitte mit Marke und Modell des Players (**Problem melden…**, unter **Datei › Hilfe**). Sagen Sie es auch,
  wenn es funktioniert.

### Kann ich die Disc auf einem Computer ansehen?

VLC spielt die Videos eines Disc-Ordners, eines ISO-Abbilds oder einer gebrannten Disc ab, mit ihren
Tonspuren und Untertiteln; es beherrscht nicht jede Art von Blu-ray-Menü. Kommerzielle
Blu-ray-Wiedergabeprogramme zeigen die Menüs.

### Kann ich mein Projekt auf einen anderen Computer bringen?

Ja. Kopieren Sie den Ordner des Projekts mit seinen Videos (bewahren Sie die Videos im Ordner des
Projekts oder in Ordnern darin auf). Öffnen Sie das Projekt auf dem anderen Computer: Wird eine Datei
nicht gefunden, bietet BDStyler an, in einem Ordner danach zu suchen.

### Soll ich für das Videoformat 1080 oder 720p wählen?

1080, wenn Sie keinen Grund haben. Es ist das Format fast aller Discs, die ausprobiert wurden, und jeder
Blu-ray-Player liest es. **720p ist experimentell**: BDStyler schreibt eine solche Disc und die Prüfungen
lesen sie zurück, aber **eine 720p-Disc wurde auf einem Player teilweise abgespielt, nur mit 50 Bildern pro Sekunde**
(sie startete und der Film lief; mehr wurde nicht geprüft), also kann niemand sagen, dass Ihre abgespielt
wird. Wählen Sie es zum Experimentieren oder wenn eine Quelle oder ein Player
es verlangt, und probieren Sie die Disc auf Ihrem Player aus, bevor Sie viele brennen. Die Änderung des
Formats im Fenster **Disc kompilieren** wandelt die Menüs um und verschiebt die Bildrate auf die
Bildrate gleicher Taktung (25 wird 50, 29,97 wird 59,94), in einem Schritt, den **Strg+Z** zurücknimmt. Siehe
[Die Disc erstellen](09-making-the-disc.md#kodierung).

### Warum wird mein DTS-Ton (oder TrueHD oder FLAC) in Dolby Digital umgewandelt?

Weil BDStyler das schon immer so gemacht hat und jeder Blu-ray-Player Dolby Digital (AC-3) liest. Eine
DTS- oder verlustfreie Spur wird in AC-3 umgewandelt, ab sechs Kanälen in 5.1, darunter in Stereo, mit der
**AC-3-Bitrate** der Disc (192 kbit/s in Stereo und 448 kbit/s in 5.1, es sei denn, Sie wählen eine
andere). Bei der Umwandlung geht ein Teil der Qualität eines verlustfreien Tons verloren.

Um den Ton zu behalten, wählen Sie die Spur in der Tabelle **Tonspuren** des Titels aus und wählen Sie
bei **Ton der ausgewählten Spur** **Originalton (experimentell)**. Eine DTS- oder TrueHD-Spur wird dann
kopiert (TrueHD mit einem AC-3-Kern, den BDStyler hinzufügt), eine andere verlustfreie als LPCM
geschrieben. Das ist **experimentell: erst ein Player hat eine so erstellte Disc
abgespielt** (ein Panasonic DP-UB150, mit einer DTS-5.1- und einer LPCM-5.1-Spur, der Ton ging an einen
Fernseher), und DTS-HD Master Audio ließ sich dort, wo BDStyler gebaut wird, nicht einmal
ausprobieren; das Kopieren von TrueHD wurde auf keinem Player getestet. Diese Töne brauchen viel Platz, der dem Bild dann fehlt, und die Größenanzeige kann
**passt nicht** sagen, weil der Platz einer DTS-HD-Master-Audio- oder TrueHD-Spur nach oben geschätzt wird. Kann das
Blu-ray-Format einen Ton nicht unverändert tragen (Mono, 44,1 kHz, E-AC-3 …), wird er trotzdem umgewandelt,
und die Spur sagt, warum. Auf einer Disc auf DVD (AVCHD) wird eine DTS-Spur immer in AC-3 umgewandelt, und
eine verlustfreie wird als LPCM mit höchstens 48 kHz geschrieben (ein 7.1-TrueHD mit 24 Bit, das LPCM
nicht trägt, wird zu AC-3). Siehe
[Videos und Titel](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original).

### Warum wird mein Dolby-Digital-Ton erneut kodiert, wenn ich die Lautstärke normalisiere?

Weil ein **kopierter** Ton sich nicht anpassen lässt: Seine Samples werden genau so auf die Disc
geschrieben, wie die Datei sie hat. Bei angehaktem **Lautstärke normalisieren** im Fenster **Disc
kompilieren** (seit 1.3.0) wird eine Dolby-Digital-Spur (AC-3), die den Regeln folgt und die BDStyler
kopieren würde, dekodiert, auf -23 LUFS gebracht und erneut als AC-3 kodiert, mit einem **geringen
Qualitätsverlust**. Die Prüfungen nennen jede dieser Spuren und die Rate, mit der sie kodiert wird. Nehmen
Sie das Häkchen weg, und die Spur wird wieder kopiert, wie es immer war.

Ein Ton, den Sie **unverändert behalten** (der Originalton einer Spur: DTS, TrueHD, LPCM oder eine
Dolby-Digital-Spur, die Sie behalten wollten), wird nie angefasst, und die Prüfungen sagen, dass die Disc
für ihn nicht einheitlich ist. Der Pegel wurde per Softwaremessung geprüft, auf etwa 1 LU genau; er wurde
noch nicht auf einem Player ausprobiert. Siehe [die Lautstärke der Disc](05-videos-and-titles.md#die-lautstärke-der-disc).

### Braucht BDStyler eine Internetverbindung?

Nein. Die Befehle unter **Hilfe** öffnen Seiten in Ihrem Browser, das ist alles.

### Meine Videos sind in 4K oder haben 60 Bilder pro Sekunde: Kann ich sie verwenden?

Ja: BDStyler wandelt sie in Full HD um, mit der Bildrate der Disc: 23,976 Bilder pro Sekunde, es sei denn,
Sie wählen eine andere. Das Bild bleibt scharf; schnelle Bewegungen können etwas weniger flüssig wirken
als im Original. Bei Videos mit 30 oder 60 Bildern pro Sekunde (oder 25 oder 50) wählen Sie im Fenster
**Disc kompilieren** bei **Bildrate** 29.97 (oder 25); das Fenster schlägt die Bildrate vor, die zu Ihren
Videos passt: Ein Video mit 60 behält dann auf einer 29,97-Disc jedes zweite Bild, gleichmäßig, wo es auf
einer 23,976-Disc nur zwei von fünf behält, ungleichmäßig. Eine Disc mit 25 oder 29,97 wird als 1080i
geschrieben, was teilweise auf einem Player abgespielt wurde (sie startete und der Film lief; mehr wurde
nicht geprüft); die experimentelle Wahl **Natives 1080i** eines
Titels kann dort die ganze Bewegung eines Videos mit 50 oder 60 Bildern pro Sekunde behalten (siehe
[Videos und Titel](05-videos-and-titles.md#wiedergabe)).

Zurück zum [Inhalt](README.md).
