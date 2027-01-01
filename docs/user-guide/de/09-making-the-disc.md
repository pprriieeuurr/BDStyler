# 9. Die Disc erstellen

**Kompilieren** macht aus dem Projekt eine echte Disc, auf Ihrer Festplatte: Die Videos werden ins
Blu-ray-Format umgewandelt, die Menüs und die Untertitel gezeichnet und die Dateien der Disc geschrieben,
dann in ein ISO-Abbild gepackt, das zum Brennen bereit ist. Noch wird nichts gebrannt.

Öffnen Sie das Fenster **Disc kompilieren** mit **Kompilieren** in der Werkzeugleiste, **Datei ›
Disc kompilieren** oder **Strg+Umschalt+B**. Speichern Sie zuerst Ihr Projekt: BDStyler sichert Ihre
Änderungen vor dem Kompilieren, aber ein gespeichertes Projekt ist sicherer.

![Das Fenster Disc kompilieren, nachdem die Disc geschrieben wurde: die Prüfungen, das Protokoll und die Schaltflächen, die den Ordner öffnen, die Disc diagnostizieren oder brennen](../../images/de/compile-dialog.webp)

## Ausgabe

* **Disc-Ordner**: der Ordner, in den die Disc geschrieben wird. Er muss leer sein oder darf noch nicht
  existieren; BDStyler schlägt einen freien Namen neben dem Projekt vor, oder in dem Ordner, den Sie für
  Ihre Discs gewählt haben. Er wird zwei Ordner enthalten, `BDMV` und `CERTIFICATE`: die Disc, genau so, wie
  sie gebrannt wird. Der **Stern** neben **Durchsuchen…** merkt sich den Ordner, der diesen enthält (ein
  leerer Ordner, den Sie gewählt haben, wird selbst gemerkt, und die Disc kommt hinein): Die nächsten Discs
  werden darin vorgeschlagen (ein zweiter Klick kehrt neben das Projekt zurück). Diesen Ordner stellt man
  auch unter **Datei › Einstellungen**, **Kompilierte Discs**, ein.
* **Auch ein ISO-Abbild erstellen (UDF 2.50, erneut gelesen und geprüft)**: die Disc, in eine einzige
  `.iso`-Datei gepackt, die Datei, die gebrannt wird. Lassen Sie das Häkchen gesetzt. Ist das Abbild
  erstellt, liest BDStyler es zur Prüfung zurück. Es ermöglicht auch, eine gebrannte Disc später zu
  überprüfen ([Eine Disc überprüfen](10-burning.md#eine-disc-überprüfen)). BDStyler merkt sich Ihre Wahl
  für die nächsten Discs.
* **ISO-Abbild**: wohin das Abbild kommt, vorgeschlagen neben dem Disc-Ordner.
* **Disc am Ende der Kompilierung brennen**: Haken Sie es an, um ohne Warten zu brennen, wenn schon eine
  leere Disc im Brenner liegt (siehe [Brennen](10-burning.md)).

## Kodierung

Diese Einstellungen werden mit dem Projekt gespeichert.

* **Disc**: **BD-25 (25 GB, eine Schicht)**, **BD-50 (50 GB, zwei Schichten)** oder, seit 2.6.0,
  **DVD-5 AVCHD (4,7 GB, eine Schicht)** oder **DVD-9 AVCHD (8,5 GB, zwei Schichten)**, um die Disc auf
  einer DVD zu erstellen (experimentell, siehe [AVCHD-Discs auf DVD](#avchd-discs-auf-dvd-experimentell)):
  die leere Disc, die Sie brennen werden. BDStyler prüft, ob die Disc alles fassen kann.
* **Video**: wie die Videos umgewandelt werden.
  * **Standardqualität (CRF 19)**: eine gleichbleibende, sehr gute Qualität mit den Blu-ray-Einstellungen
    von x264. Die Größe hängt von den Videos ab. Fast immer die richtige Wahl.
  * **Hohe Qualität (CRF 17)**: ein noch getreueres Bild und größere Dateien.
  * **An die Disc angepasst**: BDStyler berechnet die Qualität, die die gewählte Disc füllt, nicht mehr.
    Nützlich bei langen Videos: drei Stunden Video auf einer BD-25 zum Beispiel. Die Prüfungen warnen
    Sie, wenn die Qualität für hohe Auflösung zu niedrig würde.
* **Videoformat**: **1080 (1920 × 1080)**, das Format der Blu-ray-Discs, oder **720p (1280 × 720),
  experimentell**. **Ein Player hat eine 720p-Disc teilweise abgespielt, nur mit 50 Bildern pro Sekunde**
  (die Disc startete und der Film lief; mehr wurde nicht geprüft): 23,976 und 59,94 sind **noch auf keinem
  Player ausprobiert**, behalten Sie also 1080 für eine Disc, auf die es ankommt. Auf einer 720p-Disc sind die Filme und die Menüs 1280 × 720 und
  progressiv, mit 23,976, 50 oder 59,94 Bildern pro Sekunde; es gibt kein natives 1080i (die Wahl
  **Deinterlacing** des Titels funktioniert weiterhin), und ein Video wird nur dann ohne Neukodierung
  kopiert, wenn es schon 1280 × 720 hat, progressiv, mit der Bildrate der Disc (ebenfalls experimentell).
  Die Wahl des Formats ändert drei Dinge **in einem Schritt** für **Strg+Z** (schließen Sie zuerst das
  Fenster): das Format, die Bildrate (auf die Bildrate derselben Taktung im neuen Format: 25 wird 50,
  29,97 wird 59,94, 23,976 bleibt, und zurück) und **jedes Menü**, das mit seinen Elementen auf die Größe
  der Disc umgewandelt wird. Die Statusleiste sagt, was gemacht wurde.
* **Bildrate**: die Zahl der Bilder pro Sekunde der ganzen Disc. Auf einer 1080-Disc **23.976** (die
  Bildrate des Kinos), **25** oder **29.97**; auf einer 720p-Disc **23.976**, **50** oder **59.94**. Die
  Liste folgt dem Videoformat. Wählen Sie die Bildrate der meisten Ihrer Videos: Ein Video mit einer
  anderen Bildrate wird umgewandelt, wobei Bilder wiederholt oder ausgelassen werden, und die Prüfungen
  sagen, wie viele es bei jedem Titel sind (auf einer 720p-Disc läuft ein Video mit 25 oder 29,97 mit 50
  oder 59,94, jedes Bild doppelt). Eine Ausnahme: Ein 1080p-Video mit 50 oder 59,94, dessen Kopie Sie
  für eine Blu-ray erzwingen ([Videos und Titel](05-videos-and-titles.md#wiedergabe)), wird nicht umgewandelt. Unter der
  Liste nennt BDStyler die Bildrate, die zu Ihren Videos
  passt, wenn sie nicht die gewählte ist (ein Video mit 50 oder 60 Bildern pro Sekunde zählt als eines
  mit 25 oder 30), mit einer Schaltfläche, sie zu verwenden. BDStyler ändert die Bildrate nie von selbst,
  außer wenn Sie das Videoformat der Disc ändern: Dann nimmt es die Bildrate derselben Taktung. Eine Disc
  mit 25 oder 29,97 wird als 1080i geschrieben, **teilweise auf einem Player abgespielt** (die Disc startete und der Film lief;
  mehr wurde nicht geprüft); behalten Sie
  23,976 für eine Disc, auf die es ankommt, es sei denn, Ihre Videos haben 25 oder 30. Die Wahl ist ein
  Schritt für **Strg+Z** (schließen Sie zuerst das Fenster). Ein Projekt, das eine Bildrate enthält,
  die BDStyler in seinem Format nicht schreiben kann (zum Beispiel 24 oder, auf einer 720p-Disc, 25), zeigt
  sie als **nicht unterstützt** und lässt sich nicht kompilieren, bis Sie eine aus der Liste wählen. Siehe
  auch [die Bildrate der Disc](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) und
  [720p-Discs](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (beide auf Englisch).
* **Untertitel**: das Aussehen aller aus Text gezeichneten Untertitel, rechts im Fenster, mit einer Vorschau
  eines zweizeiligen Beispiels, die jeder Wahl folgt: die **Größe** (**Klein**, **Normal**, **Groß**), die
  **Farbe** (**Weiß**, **Gelb**), die **Kontur** (**Dünn**, **Normal**, **Dick**: die Breite der schwarzen
  Linie um die Buchstaben) und der **Rand** (**Klein**, **Normal**, **Groß**: der Abstand vom unteren Rand
  des Bildes und, bei einem Untertitel, der dort steht, vom oberen Rand; die gepunktete Linie der Vorschau
  ist der Titelsicherheitsbereich, den die Untertitel mit der üblichen Schrift nicht verlassen; nehmen Sie
  bei einer eigenen Schrift einen größeren Rand, wenn ihre Akzente oder ihre Unterlängen darüber
  hinausragen), und ein Kästchen, **Kasten hinter dem Text (experimentell)**: ein schwarzer Kasten, zu 60 %
  deckend, hinter jeder Zeile, der in der Vorschau zu sehen ist (der Text rückt um den Innenabstand des
  Kastens nach oben, sodass der Kasten am gewählten Rand bleibt, und die Zeilen sind um das Doppelte dieses
  Innenabstands schmaler, sodass ein langer Untertitel eine Zeile mehr brauchen kann). Die Liste **Schrift**
  bietet die auf Ihrem Computer installierten Schriften, nach **Standardschrift** (die übliche serifenlose Schrift,
  die jede frühere Disc verwendete). Eine Schrift, die Ihrem Computer fehlt, weil das Projekt auf einem
  anderen erstellt wurde, bleibt in der Liste als **fehlt** gewählt, und die Prüfungen sagen, dass die
  Untertitel mit der üblichen Schrift gezeichnet werden; wählen Sie eine andere, oder öffnen Sie das Projekt
  auf einem Computer, der sie hat (das Projekt behält den Namen). Jede Wahl ist ein Schritt für **Strg+Z**.
  Aus einem Blu-ray-Video kopierte Untertitel und Bild-Untertitel, die aus einer DVD oder einer
  Fernsehaufnahme umgewandelt wurden (experimentell, seit 1.5.0), behalten ihr eigenes Aussehen. Die Kontur,
  der Rand und die Schrift wurden noch nicht auf einem Player ausprobiert, und **der Kasten ist
  experimentell**: Seine Bilder sind größer, und sein Schwarz ist eine der teilweisen Deckkräfte der Palette
  des Streams, zwei Dinge, mit denen noch kein Player ausprobiert wurde (die Prüfungen sagen das, wenn er
  an ist). Mit dem üblichen Aussehen, **Normal** und ohne Kasten, ist die Disc die, die jede frühere
  Version erstellt hat.
* **AC-3-Bitrate**: wie viel Platz jeder Ton einnimmt, den BDStyler in Dolby Digital (AC-3)
  **umwandelt**. **Automatisch (192 / 448 kbit/s)**, die Vorgabe, schreibt, was BDStyler immer
  geschrieben hat: 192 kbit/s für eine Stereospur und 448 kbit/s für eine 5.1-Spur. Die anderen
  Einträge, von **192 kbit/s** bis **640 kbit/s** (das Höchste, was eine Blu-ray erlaubt), legen die Rate
  jeder umgewandelten Spur fest. Eine höhere Rate bewahrt mehr vom Ton und nimmt dem Bild mehr Platz; eine
  Rate über 448 kbit/s bringt bei einer Stereospur nichts. Nur umgewandelte Spuren folgen ihr, und der AC-3-Kern eines
  behaltenen TrueHD (automatisch 640 kbit/s bei 5.1): Eine AC-3-Spur, die unverändert kopiert wird, behält ihre eigene Rate, und die Musik der Menüs bleibt bei
  192 kbit/s. Die Größenanzeige folgt der Wahl. Sie ist ein Schritt für **Strg+Z** (schließen Sie zuerst
  das Fenster). Um den Originalton einer Spur zu behalten, statt ihn umzuwandeln, siehe
  [den Ton einer Spur](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original)
  (experimentell).
* **Lautstärke normalisieren (EBU R128, -23 LUFS)** (seit 1.3.0): Ist es angehakt, wird jeder Ton, den
  BDStyler **kodiert**, auf denselben Pegel gebracht, sodass beim Wechsel von einem Titel zum anderen oder
  von einem Menü zu seinem Film niemand an der Lautstärke drehen muss. BDStyler misst jeden Ton zuerst und
  hebt oder senkt ihn dann um einen festen Betrag, nie mehr, als nötig ist, damit seine Spitzen nicht
  übersteuern (eine Spur, die den Pegel nicht erreichen kann oder sich nicht messen lässt, sagt das im
  Protokoll der Kompilierung, unter ihren Warnungen, sobald der Ton gemessen ist: Die Prüfungen davor
  können es nicht wissen). Es ist **standardmäßig aus**: Eine ohne es erstellte Disc wird genau so
  geschrieben wie immer. Drei Dinge sind zu wissen:
  * **Ein Ton, der unverändert behalten wird, wird nie angefasst**: eine DTS-, TrueHD- oder LPCM-Spur, die als
    Original behalten wird, oder eine Dolby-Digital-Spur, die Sie behalten wollten, bleibt auf ihrem
    eigenen Pegel, und die Prüfungen nennen jede von ihnen.
  * **Eine Dolby-Digital-Spur (AC-3), die kopiert würde, wird erneut kodiert**, mit einem geringen
    Qualitätsverlust, weil sich eine Kopie nicht anpassen lässt. Die Prüfungen nennen jede Spur, mit der
    Rate, mit der sie kodiert wird.
  * **Die Kompilierung dauert länger**: Jeder Ton wird noch einmal gelesen, um gemessen zu werden (etwa
    25 Sekunden bei einer Stunde Stereo, 2,5 Minuten bei zwei Stunden 5.1).

  Der Pegel wurde **per Softwaremessung geprüft** (das Messgerät `ebur128` von ffmpeg, auf etwa 1 LU
  genau am Ziel), und das Ergebnis wurde **noch nicht auf einem Player ausprobiert**: Erstellen Sie
  zuerst eine wiederbeschreibbare Disc oder einen Ordner, wenn es auf sie ankommt. Die Größenanzeige und
  die Prüfungen folgen der Wahl. Sie ist ein Schritt für **Strg+Z** (schließen Sie zuerst das Fenster).
  Siehe auch [die Lautstärke der Disc](05-videos-and-titles.md#die-lautstärke-der-disc).
* **Entwurfsmodus: schnelle Kodierung, NICHT konform (für Tests)**: wandelt viel schneller um, aber nicht
  nach den Blu-ray-Regeln. Nützlich, um ein Projekt schnell am Computer zu prüfen; **brennen Sie nie einen
  Entwurf**: BDStyler bietet ihn nicht zum Brennen an.

Sie müssen dieses Fenster nicht öffnen, um zu sehen, was die Einstellungen **Disc** und **Video** mit der
Größe machen, oder um sie zu ändern: Die **Größenanzeige** der Werkzeugleiste zeigt Ihnen schon während
der Bearbeitung, wie viel Platz die Disc höchstens belegen darf, und ihr Menü wählt den Disc-Typ und die
Videoqualität, in denselben Projekteinstellungen. Sie rechnet jedes Video mit seiner höchsten Rate, ist
also eine Obergrenze, nie ein Versprechen, und wird ab 90 % der Disc bernsteinfarben ([Die
Größenanzeige](04-the-window.md#die-größenanzeige)). Solange dieses Fenster geöffnet ist, ist sie
ausgegraut. Die Anzeige zählt auch den Ton mit der Rate, die er auf der Disc haben wird: Wählen Sie eine
höhere **AC-3-Bitrate** oder behalten Sie den Originalton einer DTS-Spur (nicht auf einer DVD, wo er
umgewandelt wird), und die Zahl steigt. Der Platz einer DTS-HD-Master-Audio-Spur wird nach oben geschätzt
(siehe [den Ton einer Spur](05-videos-and-titles.md#der-ton-einer-spur-umgewandelt-oder-das-original)),
sodass die Anzeige sagen kann, dass eine Disc nicht passt, obwohl sie passen würde.

## AVCHD-Discs auf DVD (experimentell)

Seit 2.6.0 kann **Disc** auch **DVD-5 AVCHD** oder **DVD-9 AVCHD** sein: Die Disc ist dann eine
**AVCHD**-Disc, in hoher Auflösung auf einer DVD, mit denselben Bildern und Menüs wie eine Blu-ray-Disc.

> [!WARNING]
> **Noch keine AVCHD-Disc von BDStyler wurde auf irgendeinem Player ausprobiert.** Es braucht einen
> **Blu-ray-Player, der AVCHD-Discs liest**: Ein DVD-Player kann sie nicht abspielen. Die Prüfungen des
> Fensters **Disc kompilieren** sagen das, und die oben in diesem Fenster angezeigte Disc ist
> bernsteinfarben. Probieren Sie eine solche Disc auf Ihrem Player aus, bevor Sie sich darauf verlassen.

Menüs, Kapitelmenüs, Pop-up-Menüs und Untertitel funktionieren wie auf einer Blu-ray-Disc, und die Disc
kann auch 720p sein. Die Unterschiede:

* **Raten**: das Video mit höchstens 16 Mbit/s und der ganze Stream (Video, Ton und Untertitel) mit
  höchstens 18 Mbit/s. Ein Video, das ohne Neukodierung kopiert werden sollte, wird stattdessen
  umgewandelt, wenn seine durchschnittliche Rate oder die angegebene Spitzenrate über 16 Mbit/s liegt,
  außer wenn Sie [die Kopie erzwingen](05-videos-and-titles.md#wiedergabe). Ein
  [Video hinter einem Menü](06-menus.md#ein-video-hinter-einem-menü) wird mit höchstens 8 Mbit/s umgewandelt
  (10 auf einer Blu-ray-Disc).
* **Ton**: AC-3 oder LPCM, mit 48 kHz. Eine DTS-Spur, die behalten werden sollte, wird in AC-3
  umgewandelt, ein TrueHD als LPCM geschrieben (ein 7.1 mit 24 Bit, das LPCM nicht trägt, als AC-3), und eine
  LPCM-Spur mit 96 oder 192 kHz wird mit 48 kHz geschrieben; die Prüfungen sagen das.
* **Platz**: 4,7 GB auf einer DVD-5, 8,5 GB auf einer DVD-9. Bei der höchsten Rate fasst eine DVD-5 etwa
  35 Minuten Video. **An die Disc angepasst** füllt die DVD.

Die Kompilierung schreibt denselben Disc-Ordner (`BDMV` und `CERTIFICATE`) und dieselbe Art von
ISO-Abbild (UDF 2.50) wie für eine Blu-ray-Disc, mit als AVCHD gekennzeichneten Dateien; Softwareplayer,
die libbluray verwenden, öffnen es. Zum Brennen siehe [Eine DVD](10-burning.md#eine-dvd-experimentell).

## Die Prüfungen

Bevor Sie auf **Kompilieren** klicken, sagt die Liste **Prüfungen** Zeile für Zeile, was BDStyler
gefunden hat:

* **✗**, rot: ein **Fehler**. Die Disc kann nicht erstellt werden, bis Sie ihn beheben. Die Zeile sagt,
  was und wo.
* **⚠**: eine **Warnung**. Die Disc kann erstellt werden, aber etwas wird nicht so sein, wie Sie es
  vielleicht erwarten: ein Video, dessen Bildrate umgewandelt wird, eine Tonspur, die an Qualität
  verliert, eine ausgeblendete Schaltfläche, ein Menü mit Musik oder mit einem Video dahinter, ein
  Pop-up-Menü, eine Foto-Diashow oder eine Schaltfläche **Wiedergabe fortsetzen** (alle experimentell), eine
  Größe über 90 % der gewählten Disc (bisher wurde noch keine bis zur Kapazitätsgrenze gefüllte Disc
  gebrannt) …
* **✓**: eine gute Nachricht, etwa dass die Größe mit Spielraum auf die gewählte Disc passt.

Die Liste sagt auch, wie die Videos umgewandelt werden und wie viel Platz die Disc im Vergleich zum
freien Platz auf Ihrer Festplatte brauchen kann.

Die Fehler, denen Sie am ehesten begegnen, und was zu tun ist:

| Fehler | Was tun |
|---|---|
| Ein Titel hat kein Video | den Platzhalter füllen (**Videos hinzufügen…**, rechts neben **Prüfungen**, schließt das Fenster und fragt nach den Dateien), oder über den Titeln auf **Leere Platzhalter entfernen** klicken |
| Ein Menü hat keine Schaltfläche | eine Schaltfläche hinzufügen: Ein Disc-Menü braucht mindestens eine |
| Ein Element ragt über den Rahmen des Menüs hinaus | es in den Rahmen des Menüs zurückschieben (die Größe der Disc) |
| Ein Menü hat nicht die Größe der Disc | auf einen leeren Teil des Menüs klicken, dann auf der Registerkarte **Eigenschaften** auf **In das Disc-Format umwandeln** (oder das Videoformat im Fenster **Disc kompilieren** ändern, was jedes Menü umwandelt) |
| Zwei Schaltflächen eines Pop-up-Menüs überlappen sich | sie auseinanderrücken: Das Format der Discs erlaubt es nicht |
| Der Bereich einer Schaltfläche mit [getrenntem Text](07-buttons.md#text-getrennt-vom-bild) überlappt eine andere Schaltfläche | sie auseinanderrücken |
| Eine Datei fehlt (Video, Untertitel, Musik, Video hinter einem Menü, Foto einer Diashow) | sie zurücklegen oder erneut auswählen |
| ffmpeg wird nicht gefunden | siehe [ffmpeg installieren](02-installing.md#ffmpeg-installieren) |

Die [Referenz der Prüfungen](../../reference/checks.md) (auf Englisch) listet jede Meldung.

## Kompilieren

Klicken Sie auf **Kompilieren**. Der Teil **Fortschritt** zeigt den Prozentsatz, den aktuellen Schritt
(das Umwandeln jedes Titels, das Zeichnen der Menüs und Untertitel, das Schreiben der Disc, das Erstellen
des Abbilds, sein Zurücklesen), die vergangene Zeit und eine Schätzung der verbleibenden Zeit. Das
Protokoll darunter hält jeden Schritt fest. Auf einem kleinen Bildschirm öffnet sich das Fenster nicht
größer als der Bildschirm, und wenn der Bildschirm die Einstellungen nicht zusammen mit dem Fortschritt
fassen kann, werden die Einstellungen ausgeblendet, sobald das Kompilieren beginnt, damit der Fortschritt,
das Protokoll und die Schaltflächen sichtbar bleiben.

* Das Umwandeln der Videos ist der lange Teil: Rechnen Sie ungefähr mit der Länge der Videos, mehr auf
  einem bescheidenen Computer oder in hoher Qualität. Auch jedes Menü mit einem
  [Video dahinter](06-menus.md#ein-video-hinter-einem-menü) wird umgewandelt, in ein paar Minuten: Das
  Protokoll sagt *Kodierung des Menüs „…“ mit Hintergrundvideo (einige Minuten)…*.
* Aus einer [Foto-Diashow](05-videos-and-titles.md#foto-diashows-experimentell) (experimentell, seit 2.11.0)
  wird zuerst ein Video gemacht (*Diashow „…“: Foto 3 von 40*, dann ihre Musik), das dann wie die anderen
  umgewandelt wird. Das braucht etwas Platz für eine temporäre Datei im Ordner der Disc. **Noch auf keinem
  Player ausprobiert.**
* Sie können an anderen Dingen weiterarbeiten. BDStyler lässt sich während des Kompilierens nicht
  beenden. Ist beim Ende der Kompilierung ein anderes Fenster im Vordergrund, macht BDStyler auf sich
  aufmerksam (unter Windows blinkt seine Schaltfläche in der Taskleiste), außer wenn das Brennen dann
  von selbst beginnt.
* **Kompilierung abbrechen** hält sofort an und löscht, was geschrieben wurde. Das Schließen des
  Fensters fragt vorher nach.
* Zeigt eine Schaltfläche eine **Video-Miniatur** (experimentell, seit 2.2.0), werden als Erstes die Bilder
  aus den Videos genommen: Ein kleines Fenster, **Miniaturen werden extrahiert …**, mit einer Schaltfläche
  **Abbrechen** zeigt die Arbeit, und das Fenster lässt sich währenddessen nicht schließen. **Abbrechen**
  stoppt dort, bevor etwas erstellt wird, und das Fenster ist wieder so, wie es war. Ein Bild, das nicht
  genommen werden kann (das Video ist weg, ffmpeg schlägt fehl oder antwortet nicht), lässt das
  Wiedergabesymbol auf seiner Schaltfläche und wird im Protokoll gesagt. Danach sagt das Protokoll, wie
  viele genommen wurden: *Video-Miniaturen: 3 extrahiert, 1 mit dem Wiedergabesymbol beibehalten.* Die
  Bilder werden vor den letzten Prüfungen der Kompilierung genommen, sodass eine Kompilierung, die danach
  abgelehnt wird, sie schon genommen hat. **Nichts davon wurde bisher auf einem Player getestet**
  ([Video-Miniaturen](07-buttons.md#video-miniaturen)).
* Das Protokoll sagt auch, was die **Untertitel** verloren haben, wenn etwas verloren ging (und nichts,
  wenn nicht). Eine Spur mit einer **Verschiebung** (ab 1.5.0), die Untertitel vor den Anfang des Videos
  oder an sein Ende oder darüber hinaus schiebt, brennt sie nicht und sagt, wie viele: *3 Untertitel durch
  die Verschiebung um -1500 ms aus dem Video geschoben: nicht gebrannt* für eine aus einem Text gezeichnete
  Spur, *3 Bilder…* für eine aus dem Video kopierte PGS-Spur, *3 vor dem Anfang des Videos* für eine
  umgewandelte DVD- oder Fernsehspur. Dieselben Sätze stehen in den Warnungen, die das Fenster am Ende
  zeigt. Untertitel, die nicht hinausgeschoben wurden, und eine Spur ohne Verschiebung fügen nichts hinzu.

Am Ende zeigt das Fenster **Fertig.** und vergleicht die tatsächliche Größe der Disc mit der gewählten
Disc: Eine Disc, die für eine Schicht (BD-25, DVD-5) zu groß ist, wird gemeldet, mit dem Rat, sie auf eine
Disc mit zwei Schichten (BD-50, DVD-9) zu brennen.

* **Ordner öffnen** zeigt den Disc-Ordner.
* **Disc diagnostizieren** schließt dieses Fenster und prüft die Disc (siehe unten). Um sie danach zu
  brennen, gehen Sie über **Datei › ISO-Abbild brennen**.
* **Disc brennen…** brennt das ISO-Abbild (siehe [Brennen](10-burning.md)), auf so vielen Discs, wie Sie
  verlangen ([Mehrere Kopien brennen](10-burning.md#mehrere-kopien-brennen)). Ohne ISO-Abbild brennt es
  stattdessen den Disc-Ordner, über ein temporäres Abbild, das BDStyler zuerst schreibt und danach löscht
  ([Einen Ordner brennen](10-burning.md#einen-ordner-brennen)).

Schlägt etwas fehl, zeigt das Fenster **Fehlgeschlagen.** und im Protokoll den Grund; nichts halb
Geschriebenes bleibt zurück. Ist nur das ISO-Abbild fehlgeschlagen, bleibt der Disc-Ordner erhalten. Nach einem Fehlschlag
oder einem Abbruch öffnet **Zurück zu den Einstellungen** das Fenster erneut mit derselben Auswahl; blieb der
Disc-Ordner erhalten, schlägt es daneben einen freien vor.

## Die Disc prüfen

Die **Diagnose** liest eine fertige Disc mit eigenen Prüfungen zurück, die nicht vom Code abhängen, der
sie geschrieben hat, und öffnet sie dann mit **libbluray**, der Bibliothek, die viele Player und VLC
verwenden (wenn Ihr ffprobe sie enthält). Tun Sie das vor dem Brennen: Eine Minute jetzt kann eine Disc
retten.

* Nach einer Kompilierung: **Disc diagnostizieren**, das die Disc mit dem Projekt vergleicht.
* Für jeden Disc-Ordner und jedes ISO-Abbild: **Datei › Disc diagnostizieren**. Wählen Sie die Disc mit
  **Ordner…** oder **ISO-Abbild…**; haken Sie **Mit dem geöffneten Projekt vergleichen** an, um sie mit dem
  geöffneten Projekt abzugleichen. Klicken Sie dann auf **Diagnostizieren**.

![Die Diagnose einer Disc: was sie enthält, die Prüfungen der unabhängigen Prüfer und was libbluray daraus macht](../../images/de/diagnosis.webp)

Der Bericht sagt, was die Disc enthält (Titel, Menüs, Spuren), jede durchgeführte Prüfung und ihr
Ergebnis, was libbluray gefunden hat und was keine dieser Prüfungen beweisen kann: Nur ein Player kann
zeigen, wie sich ein Player verhält. Das Lesen einer vollen Disc dauert ein paar Minuten; Sie können es
anhalten. Die Bezeichnungen der Prüfungen sind in jeder Sprache von BDStyler englisch; jeder
fehlgeschlagenen Prüfung steht **Prüfung fehlgeschlagen** voran.

Sie können eine Disc auch nach dem Brennen diagnostizieren: Wählen Sie das Laufwerk des Brenners (etwa
`D:\`) mit **Ordner…**.

## Die Disc ohne Brennen ausprobieren

* **VLC** öffnet einen Disc-Ordner oder ein ISO-Abbild: eine schnelle Möglichkeit, die Videos anzusehen,
  den Ton zu hören und die Untertitel zu sehen. Ein Test der Menüs ist das nicht: VLC beherrscht nicht
  jede Art von Blu-ray-Menü.
* Unter Windows öffnet ein Doppelklick auf ein ISO-Abbild es wie eine Disc in einem Laufwerk, um seine
  Dateien anzusehen.

Weiter: [Brennen](10-burning.md).
