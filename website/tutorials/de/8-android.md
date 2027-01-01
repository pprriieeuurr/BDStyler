+++
title = "Eine Disc vom Telefon"
summary = "Acht Videos, eine Vorlage, ein ISO-Abbild; ein Computer brennt es."
goal = "Die Videos des Jahres, vom Telefon geholt und auf eine Disc mit Menü gebracht. Das Telefon erstellt die Disc, ein Computer brennt sie."
minutes = 20
needs = [
    "Ein Telefon oder Tablet mit Android 8 oder neuer",
    "Bis zu acht Videos darauf",
    "Das Ladegerät dazu",
    "Nur zum Brennen: einen Computer mit [BDStyler](page:download), eine leere Disc und einen Blu-ray-Brenner",
]
cover = "android"
cover_alt = "Das Menü der Beispiel-Disc: acht Videos aus einem Jahr"
+++

Die schönsten Familienvideos bleiben oft auf dem Telefon liegen. Die Android-App von BDStyler macht daraus eine echte Blu-ray, Menü inklusive. Das Telefon erledigt alles außer dem Brennen: Kein Telefon hat einen Blu-ray-Brenner.

> [!NOTE]
> Ausprobiert wurde das auf einem einzigen Telefonmodell, einem Galaxy S26 Ultra, mit einer frühen Version der App. Sagen Sie uns Bescheid, wenn sich Ihres anders verhält.

## 1. BDStyler auf dem Telefon installieren

1. Öffnen Sie auf dem Telefon die [Download-Seite](page:download) dieser Website und laden Sie die Datei für Android herunter.
2. Öffnen Sie die Datei. Android fragt einmal, ob Ihr Browser Apps installieren darf: Erlauben Sie es und installieren Sie dann die App.

ffmpeg, das die Videos umwandelt, ist schon enthalten.

## 2. Die Videos auswählen

Öffnen Sie BDStyler. Tippen Sie unter **Disc aus Videos** auf **Videos auswählen**, wählen Sie bis zu acht aus und bestätigen Sie mit **OK**.

> [!NOTE]
> Viele neuere Telefone filmen in HDR, und das wandelt BDStyler nicht um: Auf der Disc wirken die Farben dieser Videos blass oder matt. Schalten Sie HDR aus, wenn Sie für eine Disc filmen.

## 3. Eine Vorlage wählen

Tippen Sie unter **Vorlage** auf die, die Ihnen gefällt. **Erinnerungen** ist für Videos gemacht, die nichts miteinander zu tun haben: eine Schaltfläche für jedes Video, bis zu acht. Tippen Sie dann auf **Disc vorbereiten**.

Das Telefon untersucht die Videos und sagt Ihnen, wie viel Platz die Disc höchstens braucht. Für die Arbeit ist doppelt so viel nötig: für die Disc und dann für ihr Abbild. Reicht der Platz auf dem Telefon nicht, sagt es das jetzt und nicht erst nach einer Stunde.

## 4. Die Texte der Menüs schreiben

1. Füllen Sie **Name der Disc** aus, zum Beispiel mit „Unser Jahr“.
2. Sehen Sie sich die Liste der Videos direkt darüber an. Das Telefon hat sie nach ihren Dateinamen sortiert und zeigt, welches „Video 1“ ist, welches „Video 2“ und so weiter.
3. Schreiben Sie unter **Texte der Menüs** den Titel und dann in dieser Reihenfolge den Namen jeder Schaltfläche: „Schnee“, „Karneval“, „Der Garten“ …

## 5. Die Disc erstellen

1. Schließen Sie das Telefon ans Ladegerät an: Diese Arbeit kostet viel Akku.
2. Lassen Sie den **Entwurfsmodus** ausgeschaltet. Er ist schnell, aber seine Discs sind nur zum Ausprobieren da, nie zum Brennen.
3. Tippen Sie auf **Disc kompilieren**.

Das Telefon braucht etwa so lange, wie die Videos dauern, oft auch länger. Sie können den Bildschirm ausschalten oder andere Apps benutzen: Eine Benachrichtigung zeigt den Fortschritt. Am Ende prüft das Telefon die Disc von selbst.

## 6. Das Abbild auf einen Computer kopieren

Das Ergebnis ist eine einzige Datei, ein ISO-Abbild, im Ordner `Download/BDStyler` des Telefons. Kopieren Sie es mit einem USB-Kabel, einer Speicherkarte oder über Ihren Cloud-Speicher auf einen Computer. Eine volle Disc ist eine Datei von bis zu 25 GB: Mit dem Kabel geht es am schnellsten.

## 7. Brennen

> [!NOTE]
> Bisher hat BDStyler nur unter Windows Discs gebrannt. Unter macOS und Linux nehmen Sie vielleicht lieber die Schaltfläche **Systemprogramm** im Fenster zum Brennen: Sie übergibt das Abbild an das Brennprogramm Ihres Systems.

1. Öffnen Sie BDStyler auf dem Computer und klicken Sie in der Liste links auf **ISO-Abbild brennen**. Ist schon ein Projekt offen, klicken Sie zuerst auf **Datei**.
2. Wählen Sie das Abbild, das vom Telefon kommt.
3. Legen Sie eine leere Disc in den Brenner und klicken Sie auf die blaue Schaltfläche **Brennen**.

![Das Abbild vom Telefon, bereit zum Brennen am Computer](android-burn)

Am Ende liest BDStyler die Disc zurück und vergleicht sie mit dem Abbild.

## Noch mehr auf dem Telefon

Der Teil **Projekte** der App öffnet ganze Projekte, mit ihren Menüs, ihren Titeln und den Einstellungen der Disc. Auf einem großen Tablet im Querformat bekommen Sie sogar ein Fenster wie am Computer.

Ab BDStyler 2.11.0 können Sie außerdem mehrere Elemente auf einmal auswählen, sie kopieren und einfügen, die Menüs mit einer Fernbedienung auf dem Bildschirm ausprobieren und eigene Vorlagen anlegen.

> [!WARNING]
> Dieser Editor wurde noch nie auf einem echten Telefon benutzt, und auf einem Tablet hat man ihn bisher nur laufen sehen. Was Version 2.11.0 hinzufügt, wurde noch auf keinem Telefon und keinem Tablet ausprobiert. Machen Sie eine Kopie Ihres Projekts, bevor Sie es dort ändern.

## Wie es weitergeht

- [BDStyler unter Android](guide:12-android) im Benutzerhandbuch.
- [Brennen ohne Ausschuss](tutorial:test-disc), um die Disc auszuprobieren, bevor Sie sie endgültig brennen.
