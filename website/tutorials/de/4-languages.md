+++
title = "Mehrere Sprachen"
summary = "Zwei Tonspuren, Untertitel in zwei Sprachen und ein Menü zum Auswählen."
goal = "Ein Film auf Deutsch und Englisch, mit oder ohne Untertitel, und ein Menü, in dem man einmal für die ganze Disc wählt."
minutes = 20
needs = [
    "BDStyler und ffmpeg, beide [installiert](page:download)",
    "Eine Videodatei, die zwei Tonspuren enthält",
    "Zwei Untertiteldateien, zum Beispiel `.srt`",
    "Etwas Übung mit BDStyler: Wie man ein Video hinzufügt, zeigt [Ihre erste Disc](tutorial:first-disc)",
]
cover = "languages"
+++

Ton und Untertitel einer Blu-ray lassen sich mit der Fernbedienung umschalten, aber da hilft nur Ausprobieren. Ein Menü mit „Deutsch“, „Englisch“ und „Englisch mit Untertiteln“ ist viel freundlicher. Wie Sie eines machen, erfahren Sie hier.

> [!NOTE]
> BDStyler verwendet die Tonspuren, die in der Videodatei stecken. Liegt Ihre zweite Sprache in einer eigenen Datei, fügen Sie zuerst beide zu einer einzigen Videodatei zusammen, etwa mit dem Programm MKVToolNix.

## 1. Das Projekt anlegen

1. Klicken Sie auf **Alle Vorlagen** (ist schon ein Projekt offen, klicken Sie zuerst auf **Datei**), wählen Sie **Film** und dann die Farbvariante **Nachtblau**, und klicken Sie auf **Projekt anlegen**.
2. Doppelklicken Sie in der Liste links auf **Film** und wählen Sie Ihren Film.
3. Speichern Sie mit **Strg+S** neben dem Film.

Auf den Bildern dieses Tutorials hat das Menü schon seine Texte und ein Foto. Wie Sie beides einfügen, zeigt [Ihre erste Disc](tutorial:first-disc#5-write-your-texts).

## 2. Die Tonspuren prüfen

Klicken Sie in der Liste links auf **Film** und scrollen Sie auf der Registerkarte **Titel** nach unten bis **Tonspuren**: Jede Zeile ist eine Tonspur der Datei. Zwei Spalten sind wichtig:

- **Sprache** ist ein Code aus drei Buchstaben: `ger` für Deutsch, `eng` für Englisch. Steht dort `und` für „unbestimmt“, doppelklicken Sie darauf und berichtigen Sie den Eintrag: Player zeigen diese Sprache an.
- **Disc** zeigt die Nummer, unter der die Spur auf der Disc liegt. Notieren Sie sich diese Nummern: Sie brauchen sie später für die Schaltflächen, außer wenn diese nach Sprache wählen (Schritt 8).

Die erste Spur läuft, wenn nichts ausgewählt wird. Mit den Pfeilen unter der Tabelle ändern Sie die Reihenfolge.

## 3. Die Untertitel hinzufügen

Klicken Sie gleich darunter, bei **Untertitel**, auf **Hinzufügen** und wählen Sie Ihre beiden Dateien. Die Sprache liest BDStyler aus dem Dateinamen: `Die Überfahrt.de.srt` ist auf Deutsch, `Die Überfahrt.en.srt` auf Englisch.

![Zwei Tonspuren und zwei Untertitelspuren, jede mit ihrer Sprache und ihrer Nummer auf der Disc](languages-tracks)

Lassen Sie **Beim Start**, wie es ist: Der Film beginnt ohne Untertitel, es sei denn, eine Schaltfläche schaltet sie ein.

## 4. Ein Menü aus einem anderen machen

Das Kapitelmenü sieht schon so aus, wie Sie es möchten. Kopieren Sie es.

1. Klicken Sie links auf das Menü **Kapitel** und dann im Menü selbst auf eine leere Stelle: Nur dort wirken die Tasten zum Kopieren. Drücken Sie **Strg+A**, um alles auszuwählen, dann **Strg+C**.
2. Klicken Sie in der Werkzeugleiste auf **Neues Menü** und drücken Sie **Strg+V**. Alles ist da, an derselben Stelle.
3. Nur der Hintergrund fehlt. Klicken Sie auf **Hintergrund**, die letzte Zeile der Ebenen, und wählen Sie dasselbe Bild wie in den anderen Menüs. Haben diese nur eine Farbe, geben Sie deren Code ein: hier `#08101F`.
4. Doppelklicken Sie auf die Überschrift. Ersetzen Sie rechts im Feld **Inhalt** den Text durch „SPRACHEN“.
5. Klicken Sie auf eine Schaltfläche der zweiten Reihe, halten Sie **Strg** gedrückt und klicken Sie auf die anderen beiden. Drücken Sie dann **Entf**.
6. Geben Sie den drei übrigen eine neue **Beschriftung**: „Deutsch“, „Englisch“, „Englisch mit Untertiteln“.

Klicken Sie mit der rechten Maustaste auf das neue Menü links im Fenster, wählen Sie **Umbenennen** und nennen Sie es „Sprachen“. Dieser Name ist nur für Sie.

## 5. Festlegen, was jede Schaltfläche tut

Noch starten diese Schaltflächen ein Kapitel. Klicken Sie auf die erste. Ändern Sie auf der Registerkarte **Eigenschaften** unter **Aktionen beim Bestätigen** ihre Aktion und fügen Sie mit der Schaltfläche **+** zwei weitere hinzu:

1. **Tonspur wählen**, mit der Nummer 1.
2. **Untertitel wählen**, auf **Aus** gestellt.
3. **Zu einem Menü wechseln**, auf **(Hauptmenü)** gestellt.

Die anderen beiden Schaltflächen haben dieselben drei Aktionen, nur mit anderen Nummern:

| Schaltfläche | Tonspur | Untertitel |
|---|---|---|
| Deutsch | 1 | Aus |
| Englisch | 2 | Aus |
| Englisch mit Untertiteln | 2 | 1 |

![Die dritte Schaltfläche wählt die zweite Tonspur und die ersten Untertitel und kehrt dann zum Hauptmenü zurück](languages-button)

> [!TIP]
> Eine Schaltfläche macht nur einen einzigen Sprung. Setzen Sie ihn ans Ende: erst die Auswahl, dann das Menü oder der Film.

> [!NOTE]
> Ab BDStyler 2.11.0 können Sie eine Spur auch nach ihrer Sprache wählen: Stellen Sie **Auswahl nach** auf **Sprache** und wählen Sie dann die **Sprache**. Schritt 8 sagt, wann das hilft.

## 6. Das neue Menü erreichbar machen

1. Gehen Sie zurück zum Hauptmenü. Klicken Sie auf die Schaltfläche **Kapitel** und drücken Sie **Strg+D**, um sie zu kopieren.
2. Ziehen Sie die Kopie unter die beiden anderen und geben Sie unter **Beschriftung** „Sprachen“ ein.
3. Ihre Aktion ist schon **Zu einem Menü wechseln**: Wählen Sie in der Liste „Sprachen“.
4. Klicken Sie auf der Registerkarte **Navigation** auf **Navigation des Menüs berechnen**. Machen Sie das auch im neuen Menü.

![Die dritte Schaltfläche des Hauptmenüs führt zu den Sprachen](languages-main)

## 7. Die Auswahl ausprobieren

Öffnen Sie das Menü „Sprachen“ und drücken Sie **F5**. Gehen Sie mit den Pfeiltasten auf „Englisch mit Untertiteln“ und drücken Sie die **Eingabetaste**: Sie sind wieder im Hauptmenü. Gehen Sie dort auf **Abspielen** und drücken Sie noch einmal die **Eingabetaste**.

![Die Simulation sagt, mit welcher Tonspur und welchen Untertiteln der Film läuft](languages-simulation)

Die Simulation zeigt, mit welchen Spuren der Film laufen würde: mit der zweiten Tonspur und den ersten Untertiteln. Probieren Sie die anderen beiden Schaltflächen genauso aus.

## 8. Auf die Reihenfolge der Spuren achten

Die Disc merkt sich die Auswahl für alle Videos, die danach laufen. Bei einer Spurnummer merkt sie sich eine *Nummer*, keine Sprache. Ist Englisch die zweite Spur des Films, aber die erste eines Extras, dann spricht das Extra Deutsch.

Geben Sie den Spuren deshalb in jedem Video der Disc dieselbe Reihenfolge, mit den Pfeilen unter den Tabellen. Oder wählen Sie nach Sprache: Stellen Sie dazu bei den Aktionen **Tonspur wählen** und **Untertitel wählen** das Feld **Auswahl nach** auf **Sprache**. Jedes Video nimmt dann seine erste Spur in dieser Sprache, egal in welcher Reihenfolge die Spuren liegen. Ein Video ohne diese Sprache spielt seine erste Tonspur und behält seine eigenen Untertitel, und die **Prüfungen** weisen darauf hin. Um die Untertitel auszuschalten, behalten Sie **Spurnummer** mit **Aus**. Die Auswahl nach Sprache ist neu in BDStyler 2.11.0 und wurde noch auf keinem Player im Wohnzimmer ausprobiert.

## Wie es weitergeht

- [Menüs nach Ihrem Geschmack](tutorial:look), damit dieses Menü nicht so schlicht bleibt.
- [Tonspuren](guide:05-videos-and-titles#audio-tracks) und [Untertitel](guide:05-videos-and-titles#subtitles) im Benutzerhandbuch: Größe und Farbe der Untertitel, ihre zeitliche Verschiebung, der unverändert übernommene Ton.
