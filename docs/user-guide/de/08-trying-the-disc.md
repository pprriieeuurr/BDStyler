# 8. Die Disc am Bildschirm ausprobieren

Bevor Sie eine Stunde mit dem Umwandeln von Videos und eine leere Disc verbrauchen, probieren Sie die Disc
in BDStyler aus. Die **Simulation** spielt die Menüs so ab, wie ein Player es tun wird: welche
Schaltfläche er zuerst hervorhebt, wohin jede Pfeiltaste führt, was jede Schaltfläche tut, was auf das
Ende jedes Titels folgt und was die Taste **Top Menu** bewirkt.

## Starten und beenden

Drücken Sie **F5** oder klicken Sie oben im Fenster auf **Simulation**. Der
Editor hört auf zu bearbeiten: Das angezeigte Menü wird zum Fernsehbild, seine Standardschaltfläche ist
hervorgehoben. Drücken Sie **Pos1**, um wie mit der Taste **Top Menu** beim Hauptmenü zu beginnen.
Zeigt der Editor das [Pop-up-Menü eines Titels](06-menus.md#das-pop-up-menü-eines-titels), läuft dieser Titel
von Anfang an, mit geöffnetem Menü. Drücken Sie erneut **F5** oder klicken Sie auf **Bearbeiten**, um zum
Bearbeiten zurückzukehren.

## Die Tasten

| Taste | Taste der Fernbedienung | Bewirkt |
|---|---|---|
| ↑ ↓ ← → | Pfeiltasten | bewegen die Hervorhebung zwischen den Schaltflächen, wie es die Navigation festlegt |
| **Eingabetaste**, **Leertaste** | OK | bestätigt die hervorgehobene Schaltfläche: Ihr Aussehen **Aktiviert** blinkt auf, dann geschehen ihre Aktionen |
| **Pos1** | Top Menu | zurück zum Hauptmenü, von überall |
| **Bild ab** | Weiter | nächstes Kapitel des laufenden Titels |
| **Bild auf** | Zurück | vorheriges Kapitel des laufenden Titels |
| **Ende** | | führt in einem Menü aus, was [an seinem Ende](06-menus.md#was-nach-einem-menü-geschieht) geschehen soll; während eines Titels springt sie an dessen Ende, um zu sehen, was danach kommt (in einer [Titelreihe](07-buttons.md#titel-nacheinander-abspielen) der nächste) |
| **P** | Pop-up | öffnet das Pop-up-Menü des laufenden Titels, über ihm, oder schließt es |

![Die Simulation: der erste Titel, aus dem Menü gestartet und bei seinem zweiten Kapitel angehalten, mit seinen Kapiteln, den gewählten Spuren und den Tasten der Fernbedienung](../../images/de/simulation.webp)

## Was Sie sehen

* **In einem Menü**: das Menü, so wie es gebrannt wird, mit der hervorgehobenen Schaltfläche in ihrem
  Aussehen **Ausgewählt**.
* **Wenn ein Titel läuft**: sein Name, das laufende Kapitel und die Ton- und Untertitelspuren, die der
  Player verwenden würde, über einer Leiste seiner Kapitel. In einer Titelreihe sagt die Kapitelzeile auch,
  welcher gerade läuft („nacheinander: Titel 2 von 6“). Das Video selbst wird nicht gezeigt (auch nicht die
  Fotos einer Diashow), und es vergeht keine Zeit: Bewegen Sie sich mit **Bild ab**, **Bild auf** und **Ende**
  durch den Titel.
* **Wenn sein Pop-up-Menü geöffnet ist**: das Menü, über demselben Bild. Die Pfeiltasten, die
  **Eingabetaste** und die Maus wirken auf seine Schaltflächen, und jede von ihnen schließt es. Während eines
  Titels ohne Pop-up-Menü tut **P** nichts, und die Statusleiste sagt es.
* **Die Statusleiste** sagt, was jede Taste bewirkt hat, zum Beispiel wohin das Ende eines Titels führt.

Die Simulation folgt der Disc, wie BDStyler sie schreiben wird: Die von einer Schaltfläche gewählte
Sprache bleibt für die folgenden Titel erhalten, eine Titelreihe geht von einem zum nächsten weiter,
**Wiedergabe fortsetzen** nimmt das verlassene Video wieder auf, das Ende eines Titels führt dorthin, wo seine
Einstellung **Am Ende** es sagt, und die Taste **Top Menu** funktioniert überall.

Lässt sich aus dem Projekt noch keine Disc machen (etwa wegen eines Platzhalters ohne Video), spielt die
Simulation trotzdem die Menüs ab, und die Statusleiste sagt, was den Rest blockiert.

## Was Sie prüfen sollten

Eine gute Probe vor jeder Disc:

1. Jede Schaltfläche jedes Menüs ist mit den Pfeiltasten erreichbar, in einer natürlich wirkenden
   Reihenfolge.
2. Die Schaltfläche, die beim Öffnen jedes Menüs hervorgehoben ist, ist die erwartete.
3. Jede Schaltfläche tut, was ihre Beschriftung sagt: der richtige Titel, das richtige Kapitel, die
   richtige Sprache.
4. Das Ende jedes Titels führt an einen sinnvollen Ort (meist zurück zu einem Menü).
5. **Pos1** (Top Menu) holt das Hauptmenü aus einem Titel und aus jedem Menü zurück.
6. Die Texte sind lesbar und bleiben in den Sicherheitsbereichen (**Ansicht › Sicherheitsbereiche**, in der
   Statusleiste).
7. Während jedes Titels mit Pop-up-Menü öffnet **P** es, seine Schaltflächen tun, was sie sagen, und eine von
   ihnen führt zurück zum Hauptmenü.

Die Simulation spielt weder die Videos (ein [Video hinter einem Menü](06-menus.md#ein-video-hinter-einem-menü)
zeigt sein erstes Bild) noch die Musik der Menüs noch die Untertitel, und sie kann nicht sagen, wie sich ein
bestimmter Player verhält. Sie beginnt mit dem geöffneten Menü, spielt also auch den Titel nicht ab, der die
Disc startet ([Videos und Titel](05-videos-and-titles.md#wiedergabe)). Die gebrannte Disc auf Ihrem Player
anzusehen bleibt die letzte Probe.

Weiter: [Die Disc erstellen](09-making-the-disc.md).
