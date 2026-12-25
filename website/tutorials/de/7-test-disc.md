+++
title = "Brennen ohne Ausschuss"
summary = "Erst eine wiederbeschreibbare Disc, dann die endgültige, zurückgelesen und verglichen."
goal = "Eine Disc, die Sie auf Ihrem eigenen Player ausprobieren, bevor Sie sie endgültig brennen, und Kopien, die Sie einzeln überprüfen können."
minutes = 20
needs = [
    "Ein fertiges Projekt: siehe [Ihre erste Disc](tutorial:first-disc)",
    "Einen Blu-ray-Brenner",
    "Eine BD-RE mit 25 GB, die sich löschen lässt, und eine BD-R für die endgültige Disc",
    "Ihren Blu-ray-Player",
]
cover = "test-disc"
cover_alt = "Das Menü der Beispiel-Disc: eine Reise rund um Island in vier Videos"
+++

Eine BD-R lässt sich nur ein einziges Mal brennen. Eine BD-RE kann man löschen und neu brennen, Hunderte Male. Machen Sie es also wie die Profis: Testen Sie auf einer BD-RE, und brennen Sie erst das fertige Ergebnis auf eine BD-R. Dieses Tutorial zeigt auch die Prüfungen, die einen Fehler entdecken, bevor er Sie eine Disc kostet.

Die Beispiel-Disc zeigt eine Reise rund um Island in vier kurzen Videos. Kurz ist hier eine gute Idee: Einen Test, der fünf Minuten dauert, macht man auch wirklich.

## 1. Die Prüfungen lesen

Öffnen Sie Ihr Projekt und klicken Sie auf **Kompilieren**. Unter **Prüfungen** hat jede Zeile ein Zeichen:

- Ein roter Kreis mit Ausrufezeichen hält alles an: ein fehlendes Video, ein Menü ohne Schaltfläche. Die Zeile sagt, was zu tun ist.
- Ein orangefarbenes Dreieck ist eine Warnung: Die Disc kann erstellt werden, aber etwas wird anders sein, als Sie vielleicht erwarten.
- Ein grünes Häkchen ist eine gute Nachricht, zum Beispiel, dass alles auf die Disc passt.
- Ein graues „i“ informiert Sie nur, zum Beispiel über die Qualität der Videos.

![Vier Warnungen zur Bildrate und die Schaltfläche, die sie alle behebt](test-disc-checks)

Hier sagen alle vier Warnungen dasselbe: Die Videos laufen mit 25 Bildern pro Sekunde, die Disc mit 23,976. Die blaue Zeile bietet die Lösung an. Klicken Sie auf **25 fps verwenden**, und die vier Warnungen verschwinden. An ihre Stelle tritt eine einzige: Discs mit 25 Bildern pro Sekunde wurden erst auf einem einzigen Player ausprobiert. Das ist ein guter Grund, Ihre Disc zuerst auf einer BD-RE zu testen.

## 2. Die Disc und ihr Abbild erstellen

1. Lassen Sie das Häkchen beim ISO-Abbild gesetzt. Das Abbild ist eine einzige Datei, die die ganze Disc enthält: Sie werden es brennen und die Discs damit vergleichen.
2. Lassen Sie den **Entwurfsmodus** ausgeschaltet. Er ist schnell, aber sein Ergebnis taugt nur für einen Blick am Computer, nie für eine Disc.
3. Klicken Sie auf die blaue Schaltfläche **Kompilieren**.

## 3. Die Disc diagnostizieren

Wenn Sie **Fertig.** lesen, klicken Sie auf **Disc diagnostizieren**. Die Diagnose beginnt von selbst.

![Die Diagnose: was die Disc enthält und das Ergebnis aller Prüfungen](test-disc-diagnosis)

BDStyler öffnet die Disc, als hätte es sie noch nie gesehen: Es zählt die Videos, die Menüs und die Sprachen, folgt den Schaltflächen und vergleicht alles mit Ihrem Projekt. Enthält Ihr ffmpeg die Bibliothek libbluray, mit der auch VLC arbeitet, öffnet BDStyler die Disc zusätzlich damit.

Schließen Sie dieses Fenster, wenn Sie das Ergebnis gelesen haben.

## 4. Am Computer ansehen

VLC öffnet den Disc-Ordner oder das ISO-Abbild. So lassen sich die Videos, der Ton und die Untertitel gut prüfen. Beurteilen Sie dort nicht die Menüs: VLC zeigt nicht jede Art von Blu-ray-Menü. Dafür gibt es die Simulation mit **F5**.

## 5. Die BD-RE brennen

> [!NOTE]
> Das Brennen wurde bisher nur unter Windows ausprobiert, mit einem einzigen Brennermodell. Unter macOS und Linux wurde noch keine Disc gebrannt: Dort nehmen Sie vielleicht lieber die Schaltfläche **Systemprogramm** im Fenster zum Brennen. Sie übergibt das Abbild an das Brennprogramm Ihres Systems.

1. Legen Sie die BD-RE in den Brenner. Klicken Sie oben im Fenster auf **Brennen**, dann auf **ISO-Abbild brennen**.
2. Wählen Sie das Abbild, das Sie gerade erstellt haben. Es liegt neben Ihrem Projekt und heißt `BDSTYLER.iso`.
3. Lassen Sie **Geschwindigkeit** auf **Automatisch** und das Häkchen bei **Disc nach dem Brennen überprüfen** gesetzt.
4. Klicken Sie auf die blaue Schaltfläche **Brennen**.

Eine neue BD-RE wird zuerst formatiert, das geht schnell. Danach wird sie etwa halb so schnell beschrieben wie eine BD-R. Die anschließende Überprüfung liest alles zurück, was geschrieben wurde.

## 6. Auf dem Player ausprobieren

Das ist der einzige Test, der zählt. Setzen Sie sich mit der Fernbedienung aufs Sofa und gehen Sie diese Liste durch:

1. Das Menü erscheint von selbst, und die richtige Schaltfläche ist hervorgehoben.
2. Die Pfeiltasten führen dorthin, wo Sie es erwarten, und jede Schaltfläche ist erreichbar.
3. Jede Schaltfläche tut, was auf ihr steht: das Video, das Kapitel, die Sprache.
4. Nach jedem Video geht es dort weiter, wo es weitergehen soll.
5. Die Taste, die das Menü zurückholt, funktioniert auch, während ein Video läuft.
6. Die Texte sind von Ihrem Platz aus lesbar, und an den Rändern ist nichts abgeschnitten.

Notieren Sie, was Sie ändern möchten.

Und wenn der Player die Disc gar nicht liest? Manche Player lesen keine BD-REs: Versuchen Sie es mit einer BD-R, bevor Sie nach einem Fehler suchen.

## 7. Verbessern und neu brennen

Ändern Sie Ihr Projekt und erstellen Sie die Disc neu. BDStyler überschreibt das vorige Abbild nicht: Das neue heißt `BDSTYLER_2.iso`, das nächste `BDSTYLER_3.iso`.

Legen Sie dieselbe BD-RE wieder in den Brenner und brennen Sie das neue Abbild. BDStyler sieht, dass die Disc nicht leer ist, und fragt Sie, bevor es sie löscht. Nur unter macOS kann es nicht sehen, was eine Disc enthält.

![Bevor BDStyler eine Disc löscht, sagt es, was sie enthält, und bittet um Ihre Bestätigung](test-disc-erase)

Jede Disc, die am Computer erstellt wurde, heißt „BDSTYLER“: Vergewissern Sie sich, dass es Ihr voriger Test ist, und antworten Sie dann mit **Ja**. Fangen Sie so oft von vorn an, wie es nötig ist: Dafür ist diese Disc gemacht.

## 8. Die endgültige Disc brennen

Stimmt auf dem Fernseher alles? Legen Sie eine BD-R in den Brenner und brennen Sie das Abbild Ihres letzten Tests, das mit der höchsten Nummer. Am Ende zählt eine einzige Zeile:

![Das Ergebnis der Überprüfung: Die Disc ist mit dem Abbild identisch](test-disc-verified)

**Disc gebrannt und überprüft: Sie ist mit dem Abbild identisch.** Kein einziges Byte weicht ab. Brauchen Sie mehrere Discs, stellen Sie bei **Kopien** die Anzahl ein: Jede wird auf dieselbe Weise überprüft. Bisher wurde das nur mit einem simulierten Brenner ausprobiert.

> [!TIP]
> Bewahren Sie das ISO-Abbild auf. In einem Jahr legen Sie eine Disc in den Brenner, klicken auf **Brennen**, dann auf **ISO-Abbild brennen**, wählen das Abbild und klicken auf **Disc überprüfen**: BDStyler liest die Disc noch einmal und sagt Ihnen, ob sie noch in Ordnung ist. Auch das wurde nur mit einem simulierten Brenner ausprobiert, und unter macOS geht es nicht.

## 9. Von Ihrem Player berichten

Bisher haben nur zwei Player Discs von BDStyler abgespielt, und fast alle diese Discs waren mit Version 1 erstellt. Ob gut oder schlecht: Ihr Ergebnis ist viel wert für alle, die denselben Player haben. [Schreiben Sie uns](guide:11-troubleshooting#getting-help) Marke und Modell und was geklappt hat.

## Wie es weitergeht

- [Brennen](guide:10-burning) im Benutzerhandbuch: welche Discs Sie kaufen, warum 2× und alle Einstellungen.
- [Das Brennen ist fehlgeschlagen](guide:11-troubleshooting#the-burn-failed): was Sie dann versuchen können.
- [Was ausprobiert wurde, und womit](advanced:10-compatibility-and-limits#what-was-tried-on-what): die Player, der Brenner, die Systeme (auf Englisch).
