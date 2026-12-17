# 9. Die Disc erstellen

**Kompilieren** macht aus dem Projekt eine echte Disc, auf Ihrer Festplatte: Die Videos werden ins
Blu-ray-Format umgewandelt, die Menüs und die Untertitel gezeichnet und die Dateien der Disc geschrieben,
dann in ein ISO-Abbild gepackt, das zum Brennen bereit ist. Noch wird nichts gebrannt.

Öffnen Sie das Fenster **Disc kompilieren** mit **Start › Kompilieren**, **Disc › Kompilieren** oder
**Strg+Umschalt+B**. Speichern Sie zuerst Ihr Projekt: BDStyler sichert Ihre Änderungen vor dem
Kompilieren, aber ein gespeichertes Projekt ist sicherer.

![Das Fenster Disc kompilieren, nachdem die Disc geschrieben wurde: die Prüfungen, das Protokoll und die Schaltflächen, die den Ordner öffnen, die Disc diagnostizieren oder brennen](../../images/compile-dialog.png)

## Ausgabe

* **Disc-Ordner**: der Ordner, in den die Disc geschrieben wird. Er muss leer sein oder darf noch nicht
  existieren; BDStyler schlägt einen freien Namen neben dem Projekt vor. Er wird zwei Ordner enthalten,
  `BDMV` und `CERTIFICATE`: die Disc, genau so, wie sie gebrannt wird.
* **Auch ein ISO-Abbild erstellen (UDF 2.50, erneut gelesen und geprüft)**: die Disc, in eine einzige
  `.iso`-Datei gepackt, die Datei, die gebrannt wird. Lassen Sie das Häkchen gesetzt. Ist das Abbild
  erstellt, liest BDStyler es zur Prüfung zurück. Es ermöglicht auch, eine gebrannte Disc später zu
  überprüfen ([Eine Disc überprüfen](10-burning.md#eine-disc-überprüfen)).
* **ISO-Abbild**: wohin das Abbild kommt, vorgeschlagen neben dem Projekt.
* **Disc am Ende der Kompilierung brennen**: Haken Sie es an, um ohne Warten zu brennen, wenn schon eine
  leere Disc im Brenner liegt (siehe [Brennen](10-burning.md)).

## Kodierung

Diese Einstellungen werden mit dem Projekt gespeichert.

* **Disc**: **BD-25 (25 GB, eine Schicht)** oder **BD-50 (50 GB, zwei Schichten)**: die leere Disc, die
  Sie brennen werden. BDStyler prüft, ob die Disc alles fassen kann.
* **Video**: wie die Videos umgewandelt werden.
  * **Standardqualität (CRF 19)**: eine gleichbleibende, sehr gute Qualität mit den Blu-ray-Einstellungen
    von x264. Die Größe hängt von den Videos ab. Fast immer die richtige Wahl.
  * **Hohe Qualität (CRF 17)**: ein noch getreueres Bild und größere Dateien.
  * **An die Disc angepasst**: BDStyler berechnet die Qualität, die die gewählte Disc füllt, nicht mehr.
    Nützlich bei langen Videos: drei Stunden Video auf einer BD-25 zum Beispiel. Die Prüfungen warnen
    Sie, wenn die Qualität für hohe Auflösung zu niedrig würde.
* **Untertitel**: die Größe (**Klein**, **Normal**, **Groß**) und die Farbe (**Weiß**, **Gelb**) aller aus
  Text gezeichneten Untertitel. Aus einem Blu-ray-Video kopierte Untertitel behalten ihr eigenes Aussehen.
* **Entwurfsmodus: schnelle Kodierung, NICHT konform (für Tests)**: wandelt viel schneller um, aber nicht
  nach den Blu-ray-Regeln. Nützlich, um ein Projekt schnell am Computer zu prüfen; **brennen Sie nie einen
  Entwurf**: BDStyler bietet ihn nicht zum Brennen an.

Sie müssen dieses Fenster nicht öffnen, um zu sehen, was die Einstellungen **Disc** und **Video** mit der
Größe machen, oder um sie zu ändern: Die **Größenanzeige** des Hauptfensters zeigt Ihnen schon während
der Bearbeitung, wie viel Platz die Disc höchstens belegen darf, und ihr Menü wählt den Disc-Typ und die
Videoqualität, in denselben Projekteinstellungen. Sie rechnet jedes Video mit seiner höchsten Rate, ist
also eine Obergrenze, nie ein Versprechen, und wird ab 90 % der Disc bernsteinfarben ([Die
Größenanzeige](04-the-window.md#die-größenanzeige)). Solange dieses Fenster geöffnet ist, ist sie
ausgegraut.

## Die Prüfungen

Bevor Sie auf **Kompilieren** klicken, sagt die Liste **Prüfungen** Zeile für Zeile, was BDStyler
gefunden hat:

* **✗**, rot: ein **Fehler**. Die Disc kann nicht erstellt werden, bis Sie ihn beheben. Die Zeile sagt,
  was und wo.
* **⚠**: eine **Warnung**. Die Disc kann erstellt werden, aber etwas wird nicht so sein, wie Sie es
  vielleicht erwarten: ein Video, dessen Bildrate umgewandelt wird, eine Tonspur, die an Qualität
  verliert, eine ausgeblendete Schaltfläche, ein Menü mit Musik (experimentell), eine Größe über 90 % der
  gewählten Disc (bisher wurde noch keine bis zur Kapazitätsgrenze gefüllte Disc gebrannt) …
* **✓**: eine gute Nachricht, etwa dass die Größe mit Spielraum auf die gewählte Disc passt.

Die Liste sagt auch, wie die Videos umgewandelt werden und wie viel Platz die Disc im Vergleich zum
freien Platz auf Ihrer Festplatte brauchen kann.

Die Fehler, denen Sie am ehesten begegnen, und was zu tun ist:

| Fehler | Was tun |
|---|---|
| Ein Titel hat kein Video | den Platzhalter füllen, oder **Titel › Leere Platzhalter entfernen** |
| Ein Menü hat keine Schaltfläche | eine Schaltfläche hinzufügen: Ein Disc-Menü braucht mindestens eine |
| Ein Element ragt über den Rahmen des Menüs hinaus | es in den Rahmen von 1920 × 1080 zurückschieben |
| Ein Menü hat 1280 × 720 | seine **Auflösung** auf 1920 × 1080 stellen |
| Eine Datei fehlt (Video, Untertitel, Musik) | sie zurücklegen oder erneut auswählen |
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
  einem bescheidenen Computer oder in hoher Qualität.
* Sie können an anderen Dingen weiterarbeiten. BDStyler lässt sich während des Kompilierens nicht
  beenden.
* **Kompilierung abbrechen** hält sofort an und löscht, was geschrieben wurde. Das Schließen des
  Fensters fragt vorher nach.

Am Ende zeigt das Fenster **Fertig.** und vergleicht die tatsächliche Größe der Disc mit der gewählten
Disc: Eine Disc, die für eine BD-25 zu groß ist, wird gemeldet, mit dem Rat, sie auf eine BD-50 zu
brennen.

* **Ordner öffnen** zeigt den Disc-Ordner.
* **Disc diagnostizieren** prüft sie (siehe unten).
* **Disc brennen…** brennt das ISO-Abbild (siehe [Brennen](10-burning.md)), auf so vielen Discs, wie Sie
  verlangen ([Mehrere Kopien brennen](10-burning.md#mehrere-kopien-brennen)). Ohne ISO-Abbild brennt es
  stattdessen den Disc-Ordner, über ein temporäres Abbild, das BDStyler zuerst schreibt und danach löscht
  ([Einen Ordner brennen](10-burning.md#einen-ordner-brennen)).

Schlägt etwas fehl, zeigt das Fenster **Fehlgeschlagen.** und im Protokoll den Grund; nichts halb
Geschriebenes bleibt zurück. Ist nur das ISO-Abbild fehlgeschlagen, bleibt der Disc-Ordner erhalten.

## Die Disc prüfen

Die **Diagnose** liest eine fertige Disc mit eigenen Prüfungen zurück, die nicht vom Code abhängen, der
sie geschrieben hat, und öffnet sie dann mit **libbluray**, der Bibliothek, die viele Player und VLC
verwenden (wenn Ihr ffprobe sie enthält). Tun Sie das vor dem Brennen: Eine Minute jetzt kann eine Disc
retten.

* Nach einer Kompilierung: **Disc diagnostizieren**, das die Disc mit dem Projekt vergleicht.
* Für jeden Disc-Ordner und jedes ISO-Abbild: **Disc › Diagnostizieren** (oder **Datei › Disc
  diagnostizieren**). Wählen Sie die Disc mit **Ordner…** oder **ISO-Abbild…**; haken Sie **Mit dem
  geöffneten Projekt vergleichen** an, um sie mit dem geöffneten Projekt abzugleichen. Klicken Sie dann
  auf **Diagnostizieren**.

![Die Diagnose einer Disc: was sie enthält, die Prüfungen der unabhängigen Prüfer und was libbluray daraus macht](../../images/diagnosis.png)

Der Bericht sagt, was die Disc enthält (Titel, Menüs, Spuren), jede durchgeführte Prüfung und ihr
Ergebnis, was libbluray gefunden hat und was keine dieser Prüfungen beweisen kann: Nur ein Player kann
zeigen, wie sich ein Player verhält. Das Lesen einer vollen Disc dauert ein paar Minuten; Sie können es
anhalten.

Sie können eine Disc auch nach dem Brennen diagnostizieren: Wählen Sie das Laufwerk des Brenners (etwa
`D:\`) mit **Ordner…**.

## Die Disc ohne Brennen ausprobieren

* **VLC** öffnet einen Disc-Ordner oder ein ISO-Abbild: eine schnelle Möglichkeit, die Videos anzusehen,
  den Ton zu hören und die Untertitel zu sehen. Ein Test der Menüs ist das nicht: VLC beherrscht nicht
  jede Art von Blu-ray-Menü.
* Unter Windows öffnet ein Doppelklick auf ein ISO-Abbild es wie eine Disc in einem Laufwerk, um seine
  Dateien anzusehen.

Weiter: [Brennen](10-burning.md).
