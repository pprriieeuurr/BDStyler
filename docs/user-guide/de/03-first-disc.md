# 3. Ihre erste Disc, Schritt für Schritt

Dieses Kapitel erstellt eine vollständige Disc in einem Durchgang: einen Film mit einem Hauptmenü und
einem Menü mit sechs Kapiteln, ausgehend von der Vorlage **Film**. Rechnen Sie mit ein paar Minuten
Arbeit, dazu der Zeit, die BDStyler zum Umwandeln des Videos braucht (etwa die Länge des Videos, oft
mehr), und zum Brennen der Disc (ein paar Minuten für eine kleine Disc, eine Stunde oder mehr für eine
volle). Die folgenden Kapitel beschreiben jeden Schritt genauer.

## Bevor Sie beginnen

* [Installieren Sie BDStyler und ffmpeg](02-installing.md) und prüfen Sie ffmpeg unter **Datei ›
  Einstellungen**.
* Legen Sie Ihr Video in einen eigenen Ordner, etwa `Dokumente\Unser Film\film.mp4`. Das Projekt wird
  ebenfalls dort gespeichert: Ein Projekt neben seinen Videos lässt sich mit ihnen zusammen verschieben
  oder kopieren, auf eine andere Festplatte oder einen anderen Computer.

## 1. Mit einer Vorlage beginnen

Starten Sie BDStyler. Seine [Ansicht Datei](04-the-window.md#die-ansicht-datei) öffnet sich auf der Seite
**Start**, die die ersten Vorlagen und Ihre letzten Projekte zeigt.

![Die Seite Neu der Ansicht Datei: das leere Projekt und die fünfzehn Vorlagen, von denen eine mit ihren drei Farbvarianten ausgewählt ist](../../images/de/start-page.webp)

* Klicken Sie auf der Seite **Start** auf **Film**: Das Projekt wird sofort angelegt, in den üblichen
  Farben der Vorlage.
* Oder klicken Sie auf **Alle Vorlagen**, um die Seite **Neu** zu öffnen: Sie zeigt jede Vorlage mit ihrem
  Inhalt und ihren **Farbvarianten** (drei je Vorlage). Wählen Sie eine und klicken Sie auf **Projekt
  anlegen**.

Das Fenster zeigt jetzt das Projekt. Links zeigt der Bereich **Menüs und Titel** die beiden Menüs der
Vorlage (**Hauptmenü** und **Kapitel**) als kleine Bilder und darunter ihren Titel **Film**, der noch kein
Video hat: Er zeigt **(auszuwählen)** und ist ein **Platzhalter**, der auf eines wartet. In der Mitte ist das
Hauptmenü im Editor geöffnet.

## 2. Ihr Video hinzufügen

Wahlweise:

* klicken Sie in der Werkzeugleiste auf **Videos hinzufügen** und wählen Sie dann Ihre Datei;
* ziehen Sie die Videodatei aus Ihrem Dateimanager und legen Sie sie im Fenster ab;
* doppelklicken Sie im linken Bereich auf den Platzhalter **Film** und wählen Sie die Datei.

BDStyler **analysiert** das Video sofort: seine Länge, sein Bild, seine Tonspuren, seine Untertitel und
seine Kapitel. Der Titel zeigt danach im linken Bereich einen farbigen Punkt und auf der Registerkarte
**Titel** rechts das Ergebnis in Worten:

| Punkt | In Worten | Bedeutung |
|---|---|---|
| grau | ○ **Video noch auszuwählen** | ein Platzhalter, der noch auf sein Video wartet (bernsteinfarben beim nächsten, den Sie füllen sollen) |
| grün | ✓ **konform** | das Video kann unverändert auf die Disc |
| bernsteinfarben | ↻ **zu konvertieren** | das Video wird beim Erstellen der Disc ins Blu-ray-Format umgewandelt (der übliche Fall: nichts zu tun) |
| bernsteinfarben | ⚠ **erzwungene Kopie** | das Video wird kopiert, obwohl es die Prüfungen einer Kopie nicht besteht, weil Sie **Kopie erzwingen** angehakt haben (siehe [Videos und Titel](05-videos-and-titles.md#wiedergabe)) |
| rot | ✗ **keine Videospur** | die Datei enthält kein Bild, das BDStyler verwenden kann: siehe [Wenn etwas schiefgeht](11-troubleshooting.md#ein-video-hat-keine-videospur) |
| rot | ✗ **erzwungene Kopie unmöglich** | die Disc kann dieses Video nicht so übernehmen, die Kompilierung würde abbrechen (siehe [Videos und Titel](05-videos-and-titles.md#wiedergabe)) |
| grau | ? **nicht analysiert** | ffprobe konnte die Datei nicht lesen, oder ffmpeg wurde nicht gefunden: siehe [Wenn etwas schiefgeht](11-troubleshooting.md#ein-video-ist-nicht-analysiert) |

Das Menü **Kapitel** der Vorlage hat sechs Kapitelschaltflächen. Wenn Ihr Video keine eigenen Kapitel
hat, legt BDStyler sechs an, gleichmäßig über seine Länge verteilt, damit jede Schaltfläche irgendwohin
führt. In Schritt 5 setzen Sie sie besser.

## 3. Das Projekt speichern

Drücken Sie **Strg+S** (oder klicken Sie oben im Fenster auf das Diskettensymbol). Wählen Sie den Ordner
Ihres Videos und einen Namen, etwa `Unser Film.bdstyler`. Von nun an speichert **Strg+S** mit einem
Tastendruck. Unter dem Namen des Projekts, oben, zeigt **Gespeichert** oder **Nicht gespeicherte
Änderungen**, ob alles gespeichert ist.

> [!TIP]
> Wenn BDStyler oder der Computer stoppt, bevor Sie gespeichert haben, gibt Ihnen BDStyler Ihre Arbeit
> beim nächsten Start zurück: Es sichert ungespeicherte Änderungen jede Minute.

## 4. Eigene Texte schreiben

Das Hauptmenü zeigt **FILMTITEL** und **Slogan, Jahr oder Regie**.

1. Doppelklicken Sie auf **FILMTITEL**: Rechts zeigt die Registerkarte **Eigenschaften** den Text, der
   Cursor steht im Feld **Inhalt**. Geben Sie den Titel Ihres Films ein.
2. Verfahren Sie mit der Zeile darunter genauso, oder löschen Sie sie: einmal anklicken, dann **Entf**
   drücken.
3. Um ein Element zu verschieben, ziehen Sie es mit der Maus; um seine Größe zu ändern, ziehen Sie eines
   der kleinen Quadrate um es herum.

Alles lässt sich rückgängig machen: **Strg+Z** macht rückgängig, **Strg+Y** stellt wieder her
(**Strg+Umschalt+Z** unter Linux und auf einem Mac), so viele Schritte zurück, wie Sie möchten.

Wenn Sie möchten, geben Sie dem Menü ein Foto als Hintergrund: Klicken Sie unten in den
[Ebenen](06-menus.md#ebenen) auf die Zeile **Hintergrund**, stellen Sie **Typ** auf **Standbild** und
wählen Sie mit der Schaltfläche **…** ein Bild (JPEG oder PNG). Es füllt das Menü;
[Menüs](06-menus.md#der-hintergrund) erklärt die anderen Möglichkeiten.

## 5. Die Kapitel setzen

Klicken Sie im linken Bereich auf den Titel **Film**: Der rechte Bereich zeigt die Registerkarte **Titel**.

![Die Registerkarte Titel eines Videos: was danach kommt, seine Kapitel sowie seine Ton- und Untertitelspuren mit dem, was jede auf der Disc wird](../../images/de/title-panel.webp)

Unter **Kapitel** ist jede Zeile ein Kapitel mit seinem Startzeitpunkt (Stunden, Minuten, Sekunden und
Millisekunden, etwa `00:12:30.000`). Klicken Sie auf einen Zeitpunkt, um ihn zu ändern. Die sechs
Schaltflächen des Menüs **Kapitel** führen der Reihe nach zu den Kapiteln 1 bis 6.

Die Namen der Schaltflächen stammen nicht von den Kapiteln: Öffnen Sie das Menü **Kapitel** (klicken Sie
im linken Bereich darauf), doppelklicken Sie auf eine Schaltfläche und geben Sie ihre neue Beschriftung
ein, etwa „Die Trauung“ statt „Kapitel 2“.

## 6. Die Disc ausprobieren

Drücken Sie **F5** (oder klicken Sie oben im Fenster auf **Simulation**): Der Editor verhält sich jetzt wie
ein Player. Die Tastatur ist die Fernbedienung:

| Taste | Taste der Fernbedienung |
|---|---|
| ↑ ↓ ← → | die Pfeiltasten: von Schaltfläche zu Schaltfläche |
| Eingabetaste | OK: die hervorgehobene Schaltfläche bestätigen |
| Pos1 | Top Menu: zurück zum Hauptmenü |
| Bild ab / Bild auf | nächstes / vorheriges Kapitel, während eines Titels |
| Ende | ans Ende des Titels springen |

Das Video selbst wird nicht gezeigt: Der Editor zeigt an, welcher Titel und welches Kapitel abgespielt
würden, und die Statusleiste sagt, was jede Taste bewirkt hat. Prüfen Sie, ob **Abspielen** den Film
startet, ob **Kapitel** das Kapitelmenü zeigt, ob jede Kapitelschaltfläche das richtige Kapitel startet
und ob **Zurück** zurückführt. Drücken Sie erneut **F5**, um zum Bearbeiten zurückzukehren.
[Die Disc ausprobieren](08-trying-the-disc.md) sagt mehr dazu.

## 7. Die Disc erstellen

Klicken Sie in der Werkzeugleiste auf **Kompilieren** (oder drücken Sie **Strg+Umschalt+B**). Das Fenster
**Disc kompilieren** öffnet sich:

![Das Fenster Disc kompilieren, nachdem die Disc geschrieben wurde: die Prüfungen, das Protokoll und die Schaltflächen, die den Ordner öffnen, die Disc diagnostizieren oder brennen](../../images/de/compile-dialog.webp)

* **Disc-Ordner** und **ISO-Abbild**: BDStyler schlägt sie neben dem Projekt vor. Lassen Sie **Auch ein
  ISO-Abbild erstellen (UDF 2.50, erneut gelesen und geprüft)** angehakt: Dieses Abbild wird gebrannt.
* **Disc**: **BD-25** für eine Disc mit 25 GB, die häufigste; **BD-50** für 50 GB. Behalten Sie hier
  **BD-25**. (Seit 2.6.0 enthält die Liste auch **DVD-5 AVCHD** und **DVD-9 AVCHD**, um die Disc auf einer
  DVD zu erstellen, ein Experiment:
  [AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell).)
* **Video**: Behalten Sie **Standardqualität (CRF 19)**.
* **Prüfungen**: Lesen Sie diese Liste. Eine rot mit ✗ markierte Zeile blockiert die Disc und sagt,
  warum; ⚠ ist eine Warnung, die Sie lesen sollten, ✓ eine gute Nachricht.
  [Die Disc erstellen](09-making-the-disc.md#die-prüfungen) erklärt jeden Fall. Mit dieser Vorlage sagen
  zwei ⚠-Zeilen, dass die Pop-up-Menüs und die Bilder der Videos in den Schaltflächen experimentell sind:
  Das ist zu erwarten, und es gibt nichts zu beheben.

Klicken Sie auf **Kompilieren**. Der Balken zeigt den Fortschritt, den aktuellen Schritt, die vergangene
und die verbleibende Zeit. Sie können Ihren Computer währenddessen weiter benutzen. **Kompilierung
abbrechen** hält alles an und löscht, was geschrieben wurde.

Wenn das Fenster **Fertig.** anzeigt, liegt die Disc auf Ihrer Festplatte, und drei Schaltflächen
erscheinen:

* **Disc diagnostizieren** liest die Disc mit Prüfungen zurück, die unabhängig davon sind, wie sie
  geschrieben wurde. Nutzen Sie sie: Das dauert eine Minute und findet Probleme vor dem Brennen. Dieses
  Fenster schließt sich dabei.
* **Ordner öffnen** zeigt den Disc-Ordner.
* **Disc brennen…** öffnet das Brennfenster mit dem ISO-Abbild.

## 8. Brennen

1. Legen Sie eine leere **BD-R** oder eine **BD-RE** in den Brenner (siehe [welche Disc
   kaufen](10-burning.md#welche-disc-kaufen)).
2. Klicken Sie auf **Disc brennen…**. Nach einer Diagnose gehen Sie stattdessen über **Datei › ISO-Abbild
   brennen** und wählen das ISO-Abbild, das Sie gerade erstellt haben. Das Fenster findet Brenner und Disc
   von selbst; zeigt es nichts an, warten Sie ein paar Sekunden oder klicken Sie auf **Aktualisieren**.
3. Behalten Sie **Geschwindigkeit: Automatisch**, **Kopien: 1**, **Disc nach dem Brennen überprüfen** und
   **Disc am Ende auswerfen**.
4. Klicken Sie auf **Brennen**.

![Das Fenster Disc brennen beim Schreiben: der Brenner und seine leere BD-R, die Geschwindigkeit, die Überprüfung und das Auswerfen, der Fortschritt und das Protokoll](../../images/de/burn-dialog.webp)

Das erste Megabyte kann eine halbe Minute dauern, während der Brenner seinen Laser einstellt. Danach
schreibt BDStyler die Disc, schließt sie ab, liest sie vollständig zurück, um sie mit dem Abbild zu
vergleichen, und wirft sie aus. **Trennen Sie den Brenner nicht und lassen Sie den Computer nicht in den
Ruhezustand wechseln**, solange gebrannt wird: Eine BD-R, deren Schreiben unterbrochen wurde, ist
verloren.

Um dieselbe Disc später für Freunde zu brennen, stellen Sie **Kopien** auf die Zahl der gewünschten Discs
ein ([Mehrere Kopien brennen](10-burning.md#mehrere-kopien-brennen)); um sich eine bereits gebrannte Disc
noch einmal anzusehen, klicken Sie auf **Disc überprüfen** ([Eine Disc
überprüfen](10-burning.md#eine-disc-überprüfen)).

## 9. Ansehen

Legen Sie die Disc in Ihren Blu-ray-Player. Das Hauptmenü sollte von selbst erscheinen. Probieren Sie
jede Schaltfläche, die Kapitel und während des Films die Taste **Top Menu** aus.

Funktioniert etwas nicht wie erwartet? [Wenn etwas schiefgeht](11-troubleshooting.md) listet die
üblichen Ursachen, und eine Rückmeldung hilft BDStyler sehr: Bisher haben erst zwei Player seine Discs
abgespielt.

Weiter: [Das Fenster](04-the-window.md), ein Rundgang durch alles, was die Oberfläche bietet.
