+++
title = "Eine ganze Staffel"
summary = "Sechs Folgen und eine Schaltfläche, die alle abspielt."
goal = "Ein Menü mit sechs Folgen, „Alle abspielen“ und einer weiteren Schaltfläche für das Making-of: mehr als zweieinhalb Stunden auf einer Disc."
minutes = 20
needs = [
    "BDStyler und ffmpeg, beide [installiert](page:download)",
    "Ihre Folgen und ein weiteres Video",
    "Etwas Übung mit BDStyler, zum Beispiel aus dem Tutorial [Ihre erste Disc](tutorial:first-disc)",
]
cover = "series"
+++

Eine Serie, ein Kurs, die Spiele einer Saison: Wenn gleichartige Videos nacheinander laufen sollen, hat die Vorlage **Serie** die meiste Arbeit schon erledigt. Dieses Tutorial ergänzt, was ihr fehlt: eine Schaltfläche für ein siebtes Video.

## 1. Die Folgen benennen

`Folge 1`, `Folge 2` und so weiter. Eine Null davor ist nicht nötig: BDStyler weiß, dass `Folge 2` vor `Folge 10` kommt. Das zusätzliche Video heißt `Making-of`, damit es an letzter Stelle steht.

## 2. Das Projekt anlegen und alles hinzufügen

1. Klicken Sie auf **Alle Vorlagen** (ist schon ein Projekt offen, klicken Sie zuerst auf **Datei**), wählen Sie **Serie** und dann die Farbvariante **Violett**, und klicken Sie auf **Projekt anlegen**.
2. Klicken Sie auf **Videos hinzufügen**, wählen Sie die sieben Dateien aus und öffnen Sie sie.
3. Speichern Sie mit **Strg+S**.

![Die sechs Folgen in ihren Platzhaltern und das Making-of, das am Ende dazugekommen ist](series-titles)

Die ersten sechs Videos haben die sechs Platzhalter gefüllt. Aus dem siebten ist ein neuer *Titel* am Ende der Liste geworden: So nennt BDStyler ein Video der Disc. Noch führt keine Schaltfläche dorthin.

## 3. Die Texte schreiben

Doppelklicken Sie auf den Titel der Serie und ersetzen Sie rechts im Feld **Inhalt** den Text durch Ihren eigenen. Doppelklicken Sie dann auf die Schaltfläche jeder Folge und geben Sie den Namen der Folge unter **Beschriftung** ein: „1. Der Brief“, „2. Der Schlüssel“ …

## 4. Dem siebten Video eine Schaltfläche geben

Am schnellsten geht es, wenn Sie eine Schaltfläche kopieren, die schon richtig aussieht.

1. Klicken Sie auf **Alle abspielen** und drücken Sie **Strg+D**: Eine Kopie erscheint, leicht versetzt.
2. Geben Sie auf der Registerkarte **Eigenschaften** ihre Position ein: **X** 640 und dasselbe **Y** wie bei der ersten, 290. Jetzt stehen beide Schaltflächen auf einer Linie.
3. Geben Sie unter **Beschriftung** „Making-of“ ein.
4. Unter **Aktionen beim Bestätigen** spielt die Kopie noch die Folgen nacheinander ab, wie „Alle abspielen“. Stellen Sie direkt darunter **Aktion** auf **Titel abspielen** und wählen Sie dann bei **Titel** das „Making-of“.

![Die neue Schaltfläche mit ihrer Position, ihrer Beschriftung und dem Titel, den sie abspielt](series-button)

## 5. Den Pfeiltasten den Weg zeigen

Auf der Fernbedienung muss jede Pfeiltaste von einer Schaltfläche zu einer anderen führen. Die neue Schaltfläche kommt in diesem Plan noch nicht vor.

1. Öffnen Sie die Registerkarte **Navigation** und klicken Sie auf **Navigation des Menüs berechnen**. BDStyler leitet alle Wege aus der Lage der Schaltflächen ab.
2. Um das Ergebnis zu sehen, klicken Sie unten im Fenster auf **Ansicht** und dann auf **Navigationslinks**.

![Die Wege der Pfeiltasten, als Pfeile zwischen den Schaltflächen eingezeichnet](series-arrows)

Diese Pfeile und die Nummern auf den Schaltflächen sind nur eine Hilfe für Sie: Auf die Disc kommen sie nie.

## 6. Die Größe im Blick behalten

Sechs Folgen zu je 25 Minuten und ein Making-of ergeben 2 Stunden und 45 Minuten Video. Die Größenanzeige oben im Fenster ist rot: Im schlimmsten Fall würde das nicht passen.

![Die Größenanzeige ist rot, und ihre Liste bietet eine andere Disc oder eine andere Qualität an](series-size)

Klicken Sie auf die Größenanzeige und wählen Sie **An die Disc angepasst**: BDStyler berechnet die Qualität dann so, dass die Videos die Disc füllen und gerade noch daraufpassen. Wenn Sie Discs mit 50 GB haben, wählen Sie außerdem **BD-50 (50 GB, zwei Schichten)**: Dann haben die Videos doppelt so viel Platz.

> [!NOTE]
> Auf einer Disc mit 25 GB ist die Größenanzeige dann bernsteinfarben: Die Disc wird fast voll. Eine so volle Disc wurde mit BDStyler noch nie gebrannt, und auch noch keine mit 50 GB.

## 7. Die Staffel ausprobieren

Drücken Sie **F5**, gehen Sie auf **Alle abspielen** und drücken Sie die **Eingabetaste**. Die erste Folge startet. Mit **Ende** springen Sie an ihr Ende: Die zweite folgt, dann die dritte und so weiter bis zur sechsten. Danach kommt wieder das Menü.

Starten Sie dann eine Folge aus der Mitte. Sie läuft sofort los, und wenn sie zu Ende ist, kommt wieder das Menü: Nur „Alle abspielen“ spielt die Folgen nacheinander ab. Klicken Sie auf **Alle abspielen**, um unter **Nacheinander abgespielte Titel** zu sehen, welche das sind: Setzen Sie dort das Häkchen beim „Making-of“, wenn es nach der sechsten Folge laufen soll. Mit dieser Aktion wurde noch kein Player im Wohnzimmer ausprobiert: Prüfen Sie sie auf Ihrem, wenn die Disc gebrannt ist.

Gehen Sie zum Schluss mit den Pfeiltasten auf die Schaltfläche „Making-of“ und drücken Sie die **Eingabetaste**.

## 8. Die Disc erstellen

Klicken Sie auf **Kompilieren**, lesen Sie die **Prüfungen** und machen Sie weiter wie bei [Ihrer ersten Disc](tutorial:first-disc#9-make-the-disc).

## Wie es weitergeht

- [Mehrere Sprachen](tutorial:languages), wenn Ihre Folgen zwei Tonspuren haben.
- [Brennen ohne Ausschuss](tutorial:test-disc), bevor Sie die Staffel endgültig brennen.
