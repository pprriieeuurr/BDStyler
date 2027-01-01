+++
title = "Die Hochzeit auf Blu-ray"
summary = "Vier Videos, einzeln oder nacheinander anzusehen, Ihr Foto hinter dem Menü, Ihre Namen darauf."
goal = "Der ganze Tag in vier Teilen, einzeln oder nacheinander anzusehen, ein Menü mit Ihren Namen und Ihrem Foto und Kopien für die Familie."
minutes = 20
needs = [
    "BDStyler und ffmpeg, beide [installiert](page:download)",
    "Die Videos von der Hochzeit",
    "Ein Foto von der Hochzeit",
    "Leere Discs und einen Blu-ray-Brenner, aber erst für die letzten beiden Schritte",
]
cover = "wedding"
+++

Emma und Paul haben am 13. Juni 2026 geheiratet. Ihre vier Videos dauern zusammen 2 Stunden und 40 Minuten: Da wird es auf einer Disc langsam eng, und dieses Tutorial zeigt, wie trotzdem alles passt. Wenn Sie noch nie eine Disc erstellt haben, beginnen Sie mit dem Tutorial [Ihre erste Disc](tutorial:first-disc).

## 1. Die Videos nummerieren

Kopieren Sie die Videos und das Foto in einen Ordner auf Ihrem Computer, nicht auf einen USB-Stick. Setzen Sie dann vor den Namen jedes Videos eine Nummer: `1 - Trauung`, `2 - Sektempfang`, `3 - Essen`, `4 - Feier`. BDStyler fügt Videos in der Reihenfolge ihrer Namen hinzu. So kommt jedes von selbst in den richtigen Platzhalter der Vorlage.

## 2. Die Vorlage „Hochzeit“ wählen

Klicken Sie auf **Alle Vorlagen** (ist schon ein Projekt offen, klicken Sie zuerst auf **Datei**), wählen Sie **Hochzeit** und dann eine der drei Farbvarianten. Hier im Tutorial ist es **Puderrosa**. Klicken Sie auf **Projekt anlegen**.

## 3. Alle vier Videos auf einmal hinzufügen

Klicken Sie in der Werkzeugleiste auf **Videos hinzufügen**, wählen Sie die vier Dateien aus und öffnen Sie sie.

![Die vier Videos haben die vier Platzhalter der Vorlage gefüllt](wedding-titles)

Jedes Video hat seinen Platzhalter gefüllt, und die Schaltflächen des Menüs führen schon zu den richtigen Videos. Weniger als vier Videos? Klicken Sie auf **Leere Platzhalter entfernen**, die kleine Schaltfläche mit dem Minuszeichen über der Liste. Mehr als vier? Die übrigen kommen ans Ende der Liste und brauchen noch eine Schaltfläche: [Eine ganze Staffel](tutorial:series) zeigt, wie das geht.

Speichern Sie das Projekt mit **Strg+S** neben den Videos.

## 4. Namen und Datum eintragen

Doppelklicken Sie im Menü auf die Namen und ersetzen Sie rechts im Feld **Inhalt** den Text durch Ihre eigenen. Machen Sie dasselbe mit dem Datum. Auch die Schaltflächen lassen sich so umbenennen, dort heißt das Feld **Beschriftung**.

## 5. Das Foto hinter die Texte legen

Das Foto könnte der Hintergrund des Menüs sein, aber dann wären die Farben der Vorlage verdeckt. Legen Sie es lieber fast durchsichtig über das ganze Menü: Die Farben scheinen durch, und die Namen bleiben gut lesbar.

1. Klicken Sie in der Werkzeugleiste auf **Bild** und wählen Sie das Foto.
2. Geben Sie auf der Registerkarte **Eigenschaften** seine Position und seine Größe ein: **X** 0, **Y** 0, Breite 1920, Höhe 1080.
3. Wählen Sie unter **Skalierung** den Eintrag **Füllen (beschneiden)**: Das Foto bedeckt das ganze Menü, ohne verzerrt zu werden.
4. Senken Sie auf der Registerkarte **Stil** die **Deckkraft** auf etwa 30 %.
5. Klicken Sie in der Werkzeugleiste auf **Hintergrund**: Das Foto rückt hinter alles andere. Zeigt die Werkzeugleiste nur Symbole ohne Namen, lassen Sie den Mauszeiger kurz auf einem Symbol ruhen: Dann erscheint, was es tut.
6. Setzen Sie auf der Registerkarte **Eigenschaften** das Häkchen bei **Gesperrt**. Jetzt können Sie die Texte anklicken, ohne das Foto zu verschieben.

![Das Foto hinter den Namen, mit 30 % Deckkraft](wedding-photo)

## 6. So spielt „Alle abspielen“ den ganzen Tag ab

Klicken Sie im Menü auf **Alle abspielen**. Auf der Registerkarte **Eigenschaften** steht unter **Aktionen beim Bestätigen** ihre Aktion: **Titel nacheinander abspielen**. Die Liste **Nacheinander abgespielte Titel** enthält die vier Teile, in der Reihenfolge nummeriert, in der sie laufen: Trauung, Sektempfang, Essen und Feier. Die Vorlage hat das für Sie eingerichtet. Entfernen Sie das Häkchen bei einem Teil, um ihn auszulassen, oder ändern Sie die Reihenfolge mit den Pfeilen.

Ein Teil, den Sie über seine eigene Schaltfläche wählen, läuft allein, und danach kommt wieder das Menü: Das steht auf der Registerkarte **Titel** jedes Videos unter **Am Ende**.

![„Alle abspielen“ und die Titel, die es abspielt, in ihrer Reihenfolge](wedding-play-all)

Probieren Sie es aus: Drücken Sie **F5**, gehen Sie auf **Alle abspielen** und drücken Sie die **Eingabetaste**. Mit **Ende** springen Sie ans Ende jedes Teils und sehen, was danach kommt. **F5** beendet die Simulation. Mit dieser Aktion wurde noch kein Player im Wohnzimmer ausprobiert: Prüfen Sie sie in Schritt 8 auf Ihrem.

## 7. Alles auf eine Disc bringen

Schauen Sie auf die Größenanzeige oben im Fenster. Bei 2 Stunden und 40 Minuten ist sie rot: Sie rechnet mit dem Platz, den die Videos höchstens brauchen könnten.

Klicken Sie darauf und wählen Sie **An die Disc angepasst**. BDStyler berechnet die Qualität dann so, dass die Videos die Disc füllen und gerade noch daraufpassen. Auf einer Disc mit 25 GB ist das Bild auch bei 2 Stunden und 40 Minuten Video noch sehr gut.

> [!NOTE]
> Die Größenanzeige ist dann bernsteinfarben: Die Disc wird fast voll. Eine so volle Disc wurde mit BDStyler noch nie gebrannt, ein Grund mehr, zuerst nur eine einzige zu brennen.

## 8. Die Disc erstellen und zuerst nur eine brennen

1. Klicken Sie auf **Kompilieren**, lesen Sie die **Prüfungen** und klicken Sie dann auf die blaue Schaltfläche **Kompilieren**. Das dauert etwa so lange wie die Videos selbst, oft auch länger.
2. Wenn die Disc fertig ist, klicken Sie auf **Disc diagnostizieren**. Lesen Sie das Ergebnis und schließen Sie dieses Fenster.
3. Klicken Sie oben im Fenster auf **Brennen**, dann auf **ISO-Abbild brennen**, und wählen Sie das Abbild, das BDStyler gerade erstellt hat. Es liegt neben Ihrem Projekt.
4. Brennen Sie nur eine Disc und probieren Sie auf dem Player im Wohnzimmer alles aus: jede Schaltfläche und **Alle abspielen** von einem Teil zum nächsten.

> [!TIP]
> Nehmen Sie für diese erste Disc eine BD-RE, die sich löschen lässt. [Brennen ohne Ausschuss](tutorial:test-disc) zeigt, wie das geht.

## 9. Die Kopien brennen

Ist alles so, wie Sie es möchten? Klicken Sie auf **Brennen**, dann auf **ISO-Abbild brennen**, und wählen Sie noch einmal dasselbe Abbild. Stellen Sie bei **Kopien** die Anzahl der Discs ein und klicken Sie auf die blaue Schaltfläche **Brennen**.

![Das Fenster zum Brennen, in dem fünf Kopien eingestellt sind](wedding-copies)

BDStyler überprüft jede Disc, wirft sie aus und bittet um die nächste. Legen Sie eine leere Disc ein und schließen Sie das Fach: BDStyler brennt von selbst weiter.

> [!NOTE]
> Mehrere Kopien nacheinander wurden bisher nur mit einem simulierten Brenner ausprobiert: Bleiben Sie bei den ersten beiden Discs in der Nähe. Unter macOS und Linux wurde noch keine Disc gebrannt; unter macOS brennen Sie die Kopien einzeln.

Beschriften Sie die Discs mit einem Filzstift, der dafür gemacht ist, und kleben Sie nie ein Papieretikett darauf: Es kann die Disc im Player aus dem Gleichgewicht bringen.

## Wie es weitergeht

- [Menüs nach Ihrem Geschmack](tutorial:look): Konturen, Schatten, Formen und Musik.
- [Eine Vorlage weitergeben](tutorial:share-a-template), um dasselbe Menü für eine andere Hochzeit zu verwenden.
