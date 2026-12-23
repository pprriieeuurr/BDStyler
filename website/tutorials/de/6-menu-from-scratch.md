+++
title = "Ein Menü von Grund auf"
summary = "Eine leere Seite, ein Bild, Schaltflächen mit drei Zuständen, die Pfeiltasten der Fernbedienung."
goal = "Ein Menü, das vom ersten bis zum letzten Pixel von Ihnen stammt, mit vier perfekt ausgerichteten Schaltflächen."
minutes = 30
needs = [
    "BDStyler und ffmpeg, beide [installiert](page:download)",
    "Ein Bild mit mindestens 1920 × 1080 Pixeln",
    "Vier Videos",
]
cover = "menu-from-scratch"
+++

Vorlagen sparen Zeit, aber an einer leeren Seite lernt man mehr. Nach diesem Tutorial hat ein Menü keine Geheimnisse mehr vor Ihnen.

## 1. Ein leeres Projekt öffnen

1. Klicken Sie auf **Alle Vorlagen** (ist schon ein Projekt offen, klicken Sie zuerst auf **Datei**), wählen Sie **Leeres Projekt** und klicken Sie auf **Projekt anlegen**.
2. Klicken Sie auf **Videos hinzufügen** und wählen Sie die vier Filme. BDStyler fügt sie in der Reihenfolge ihrer Namen hinzu: `1 - Frühling`, `2 - Sommer`, `3 - Herbst`, `4 - Winter`.
3. Speichern Sie mit **Strg+S**.

Die Disc hat ein einziges Menü, und das ist noch ganz leer.

## 2. Abstand zum Rand halten

Manche Fernseher schneiden die Ränder des Bildes ab. Klicken Sie unten im Fenster auf **Ansicht** und dann auf **Sicherheitsbereiche**: Zwei Rahmen erscheinen. Bleiben Sie mit den Schaltflächen im größeren und mit den Texten im kleineren. Die Rahmen sind nur eine Hilfe für Sie: Auf die Disc kommen sie nicht.

## 3. Den Hintergrund wählen

Klicken Sie auf **Hintergrund**, die letzte Zeile der Ebenen links. Wählen Sie unter **Typ** den Eintrag **Standbild** und dann mit der Schaltfläche **…** Ihr Bild.

Hat es nicht die Form eines Fernsehbilds, kommt es auf die **Skalierung** an: **Füllen (beschneiden)** füllt den Bildschirm und schneidet ab, was übersteht.

## 4. Den Titel schreiben

1. Drücken Sie **T**: In der Mitte des Menüs erscheint ein Text, der schon ausgewählt ist.
2. Geben Sie unter **Inhalt** den Titel ein, dann seine Position und seine Größe: **X** 160, **Y** 300, Breite 1600, Höhe 160.
3. Stellen Sie auf der Registerkarte **Stil** die **Größe** auf 120 und die **Ausrichtung** auf **Zentriert**, und setzen Sie das Häkchen bei **Schatten**.

![Der Titel auf dem Bild, mit seiner Größe, seiner Ausrichtung und seinem Schatten](menu-from-scratch-title)

Das Menü misst 1920 × 1080 Pixel, und **X** und **Y** zählen von seiner linken oberen Ecke aus. Hier bleiben links und rechts je 160 Pixel frei: Der Titel steht in der Mitte.

## 5. Einen dunklen Streifen hinter die Schaltflächen legen

Auf einem ruhigen Hintergrund sind Schaltflächen besser zu lesen.

1. Klicken Sie in der Werkzeugleiste auf **Form**, dann in der Liste auf **Rechteck**: Ein Rechteck erscheint.
2. Geben Sie ihm auf der Registerkarte **Eigenschaften** die ganze Breite: **X** 0, **Y** 760, Breite 1920, Höhe 200.
3. Wählen Sie auf der Registerkarte **Stil** eine sehr dunkle **Füllung** und senken Sie die Deckkraft der Farbe auf etwa 70 %, damit das Bild noch durchscheint. Hat das Farbfenster statt einer Deckkraft einen „Alphakanal“, geben Sie dort 180 ein. Stellen Sie den **Eckenradius** auf 0.
4. Gehen Sie zurück zur Registerkarte **Eigenschaften** und setzen Sie das Häkchen bei **Gesperrt**: So kann die Maus den Streifen nicht mehr aus Versehen verschieben.

## 6. Die erste Schaltfläche anlegen

1. Drücken Sie **B**: Eine Schaltfläche erscheint.
2. Geben Sie unter **Beschriftung** „Frühling“ ein, dann ihre Position und ihre Größe: **X** 140, **Y** 810, Breite 370, Höhe 100.
3. Auf der Registerkarte **Stil** legen Sie unter **Aussehen (3 Zustände)** fest, wie die Schaltfläche jeweils aussieht: **Normal** in Ruhe, **Ausgewählt**, wenn man gerade auf ihr steht, und **Aktiviert** in dem Augenblick, in dem man sie bestätigt.

![Die erste Schaltfläche auf ihrem Streifen, mit den Farben ihrer drei Zustände](menu-from-scratch-button)

Nehmen Sie sich hier Zeit: Die anderen Schaltflächen werden Kopien von dieser.

## 7. Kopieren und alles ausrichten

1. Drücken Sie **Strg+D**: Eine Kopie erscheint, leicht versetzt. Doppelklicken Sie darauf und geben Sie ihre Beschriftung ein: „Sommer“. Wiederholen Sie das für „Herbst“ und „Winter“.
2. „Winter“ ist noch ausgewählt: Geben Sie bei **X** 1410 ein. So bleiben rechts 140 Pixel frei, genauso viele wie links von „Frühling“. Die anderen können bleiben, wo sie sind.
3. Wählen Sie die vier Schaltflächen links in den Ebenen aus: Klicken Sie auf die erste, halten Sie dann **Umschalt** gedrückt und klicken Sie auf die vierte.
4. Klicken Sie in der Werkzeugleiste auf **Ausrichten**, dann auf **Oben ausrichten**.
5. Klicken Sie noch einmal auf **Ausrichten**, dann auf **Horizontal verteilen**: Jetzt haben die vier Schaltflächen denselben Abstand voneinander.

![Die Liste der Schaltfläche „Ausrichten“ und die vier ausgewählten Schaltflächen](menu-from-scratch-align)

Die erste und die letzte Schaltfläche bewegen sich nicht zur Seite, denn sie legen fest, wo die Reihe beginnt und wo sie endet.

## 8. Festlegen, was jede Schaltfläche tut

Klicken Sie auf „Frühling“. Klicken Sie auf der Registerkarte **Eigenschaften** unter **Aktionen beim Bestätigen** auf **+** und wählen Sie **Titel abspielen**, dann „1 - Frühling“. Machen Sie dasselbe mit den anderen drei.

Nach jedem Film kehrt die Disc zu diesem Menü zurück. Das ist auf der Registerkarte **Titel** jedes Videos unter **Am Ende** eingestellt.

## 9. Den Weg der Pfeiltasten festlegen

1. Öffnen Sie die Registerkarte **Navigation** und klicken Sie auf **Navigation des Menüs berechnen**.
2. Klicken Sie auf „Frühling“: Das Häkchen **Beim Öffnen des Menüs ausgewählt** ist schon gesetzt, weil es die erste Schaltfläche des Menüs ist. Soll eine andere den Anfang machen, klicken Sie auf diese und setzen Sie dort dasselbe Häkchen.
3. Klicken Sie unten im Fenster auf **Ansicht** und dann auf **Navigationslinks**: Sie sehen den Weg von einer Schaltfläche zur nächsten.

![Die Verbindungen zwischen den vier Schaltflächen](menu-from-scratch-arrows)

**(keine)** heißt, dass eine Pfeiltaste nirgendwohin führt. Das ist hier richtig so: Über und unter „Frühling“ liegt keine Schaltfläche, links davon auch nicht.

## 10. Das Menü ausprobieren

Drücken Sie **F5**. „Frühling“ ist hervorgehoben, mit den Pfeiltasten gehen Sie von einer Jahreszeit zur nächsten, die **Eingabetaste** startet einen Film, und **Ende** bringt Sie zurück. Ihr Menü funktioniert.

## Wie es weitergeht

- [Mehrere Sprachen](tutorial:languages): ein weiteres Menü und eine Schaltfläche, die dorthin führt.
- [Brennen ohne Ausschuss](tutorial:test-disc), um Ihr Menü auf dem Fernseher zu sehen.
- [Menüs](guide:06-menus) im Benutzerhandbuch: Raster, Hilfslinien, Gruppen, Ebenen.
