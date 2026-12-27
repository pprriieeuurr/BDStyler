# 10. Brennen

Beim Brennen wird das ISO-Abbild auf eine leere Disc geschrieben. BDStyler brennt es selbst, prüft die
Disc, indem es sie vollständig zurückliest, und wirft sie aus.

> [!IMPORTANT]
> Das Brennen mit BDStyler wurde unter **Windows** ausprobiert, mit **einem einzigen** Brenner (einem
> externen USB-Brenner LG BU40N) und Discs mit 25 GB. Unter macOS und Linux hatte es noch nie mit einem
> echten Brenner zu tun: Dort ziehen Sie vielleicht das [Brennprogramm Ihres
> Systems](#mit-einem-anderen-programm) vor. Das Brennen mehrerer Kopien, das Brennen eines Ordners und
> das spätere Überprüfen einer Disc wurden nur mit dem **simulierten Brenner der Tests** ausprobiert, nie
> mit einem echten Brenner und nie auf einem Player. Das gilt auch für das Brennen von **DVDs**
> (experimentell, seit 2.6.0): **Noch keine DVD wurde auf einem echten Laufwerk gebrannt**.

## Welche Disc kaufen?

| Disc | Beschreibbar | Geeignet für |
|---|---|---|
| **BD-R** 25 GB | einmal, endgültig | die endgültige Disc: die günstigste, von jedem Blu-ray-Player gelesen |
| **BD-RE** 25 GB | immer wieder (sie wird zuerst gelöscht) | Versuche: brennen, ansehen, korrigieren, auf dieselbe Disc neu brennen |
| BD-R oder BD-RE 50 GB („DL“, zwei Schichten) | | lange Videos; BDStyler hat noch keine gebrannt |
| **DVD+R**, **DVD-R** 4,7 GB | einmal, endgültig | eine [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell) (AVCHD, experimentell) |
| **DVD+RW**, **DVD-RW** 4,7 GB | immer wieder | Versuche mit einer Disc auf DVD |
| **DVD+R DL** 8,5 GB (zwei Schichten) | einmal, endgültig | eine DVD-9 (eine DVD-R DL wird nicht gebrannt) |

* **Beginnen Sie mit einer BD-RE**, solange Sie lernen: Ein Fehler kostet nichts. Für eine Disc auf DVD
  beginnen Sie mit einer **DVD+RW** oder einer **DVD-RW**.
* Ziehen Sie gewöhnliche BD-R den „LTH“-Discs vor (als günstigere „Low To High“-Discs verkauft): Manche
  Player lesen sie nicht.
* Die Discs, mit denen BDStyler ausprobiert wurde, tragen den Medien-Code `CMCMAG-BA5` (BD-R mit 25 GB)
  und sein BD-RE-Gegenstück, hergestellt von CMC Magnetics und unter mehreren Marken verkauft.

## Der Brenner

Jeder Blu-ray-Brenner (ein „BD-RE-Laufwerk“, intern oder USB) sollte genügen; ein DVD-Brenner kann keine
Blu-rays brennen. Für eine [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell) genügt
jedes Laufwerk, das DVDs brennt, ein DVD-Brenner oder ein Blu-ray-Brenner.

* Schließen Sie einen USB-Brenner direkt am Computer an, nicht über einen Hub, und mit eigenem Netzteil,
  falls er eines hat.
* Schließen Sie bei einem Laptop das Ladegerät an und sorgen Sie dafür, dass der Computer während des
  Brennens nicht in den Ruhezustand wechselt.

## Das Fenster Disc brennen

Öffnen Sie es mit **Disc brennen…** am Ende einer Kompilierung oder, um ein früher erstelltes Abbild zu
brennen, mit **Brennen** in der Werkzeugleiste (**ISO-Abbild brennen…**) oder mit **Datei › ISO-Abbild
brennen**. Wie Sie einen Disc-Ordner statt eines Abbilds brennen, steht unter [Einen Ordner
brennen](#einen-ordner-brennen).

![Das Fenster Disc brennen beim Schreiben: der Brenner und seine leere BD-R, die Geschwindigkeit, die Überprüfung und das Auswerfen, der Fortschritt und das Protokoll](../../images/de/burn-dialog.webp)

* **Abbild**: das zu brennende ISO-Abbild und seine Größe.
* **Brenner**: die Brenner des Computers. **Aktualisieren** sucht sie erneut, etwa nachdem Sie einen
  angeschlossen haben.
* **Disc**: was im gewählten Brenner liegt, alle zwei Sekunden geprüft: Legen Sie eine Disc ein, und das
  Fenster bemerkt sie von selbst. Es sagt, ob die Disc gebrannt werden kann, und wenn nicht, warum.
* **Geschwindigkeit**: **Automatisch** ist die schnellste Geschwindigkeit bis 2× bei einer Blu-ray-Disc und
  bis 4× bei einer DVD, die sicherste. Die anderen sind die, die der Brenner für diese Disc angibt, gezählt
  im 1× ihrer Art (das einer DVD ist 1,385 MB/s, weniger als ein Drittel dessen einer Blu-ray-Disc).
* **Kopien**: wie viele Discs von dem Abbild gebrannt werden, von 1 bis 99 (siehe [Mehrere Kopien
  brennen](#mehrere-kopien-brennen)). Bei jedem Öffnen des Fensters steht es auf 1.
* **Disc nach dem Brennen überprüfen**: Die Disc wird vollständig zurückgelesen und Byte für Byte mit dem
  Abbild verglichen. Lassen Sie das an: Es ist der einzige Beweis, dass die Disc in Ordnung ist.
* **Disc am Ende auswerfen**. Bei mehreren Kopien werden die Discs zwischen zwei Kopien immer ausgeworfen;
  dieses Kästchen ist die Wahl für die letzte.

Unter den Optionen übergibt **Systemprogramm…** das Abbild an das Brennprogramm Ihres Systems (siehe [Mit
einem anderen Programm](#mit-einem-anderen-programm)), und **Disc überprüfen** liest eine früher gebrannte
Disc zurück (siehe [Eine Disc überprüfen](#eine-disc-überprüfen)); unten startet **Brennen** den Brennvorgang.

Auf einem kleinen Bildschirm öffnet sich das Fenster nicht größer als der Bildschirm, und wenn der
Bildschirm die Einstellungen nicht zusammen mit dem Fortschritt fassen kann, werden sie ausgeblendet,
während eine Disc gebrannt oder überprüft wird, damit der Fortschritt, das Protokoll und die Schaltflächen
sichtbar bleiben; danach sind sie wieder da.

### Was BDStyler sich merkt

Das Fenster findet Ihren **Brenner**, Ihre **Geschwindigkeit** und das **Auswerfen** des letzten
Brennvorgangs wieder: Sie wählen sie nicht bei jeder Disc neu. Sie werden gespeichert, wenn ein
Brennvorgang beginnt, mit Ihren anderen
[Einstellungen](../../advanced-guide/06-files-and-settings.md#preferences-settingsjson) (auf Englisch), auf
diesem Computer (nie im Projekt).

* Ist dieser Brenner heute nicht angeschlossen, wählt das Fenster den ersten und vergisst die
  gespeicherte Wahl nicht: Sie wird erst ersetzt, wenn Sie mit einem anderen Brenner brennen.
* Eine Geschwindigkeit, die die Disc nicht anbietet, erscheint als **Automatisch** und wird wieder
  angefragt, sobald eine Disc sie anbietet.
* **Disc nach dem Brennen überprüfen** wird *nicht* gemerkt: Es ist jedes Mal angehakt. Eine BD-R oder eine
  DVD±R wird einmal geschrieben, und das Zurücklesen ist der einzige Beweis, dass sie in Ordnung ist; das
  Häkchen soll also nicht versehentlich von einer Disc zur nächsten entfernt bleiben. Das Entfernen gilt nur
  für das geöffnete Fenster.
* Die [Befehlszeile](../../advanced-guide/07-command-line.md#burn-burn-an-image) (auf Englisch) verwendet
  die gemerkten Einstellungen nur mit `--saved-settings`, damit ein Skript jedes Mal dasselbe tut, solange es
  nicht danach fragt.

Klicken Sie auf **Brennen**. BDStyler übernimmt den Brenner (andere Programme können ihn währenddessen
nicht nutzen), schreibt das Abbild, schließt eine BD-R oder eine DVD±R ab, liest die ganze Disc zurück und
wirft sie aus.

* Das erste Megabyte kann eine halbe Minute dauern: Der Brenner stellt seinen Laser auf die Disc ein.
* Bei 2× dauert das Schreiben einer vollen BD-R mit 25 GB etwa 45 Minuten, danach liest die Überprüfung
  sie erneut. Eine BD-RE wird etwa halb so schnell geschrieben.
* **Brennvorgang anhalten** hält ihn an. Eine einmal beschreibbare Disc (BD-R, DVD±R), deren Schreiben
  begonnen hatte, ist verloren; eine wiederbeschreibbare (BD-RE, DVD±RW) kann erneut gebrannt werden. Bei
  einer DVD-R kann ein Anhalten, nachdem der Brenner den Platz der Disc reserviert hat, aber bevor etwas
  geschrieben ist, sie unbrauchbar machen, und das Fenster sagt es.
* BDStyler lässt sich nicht beenden, solange eine Disc gebrannt oder eine Disc überprüft wird.

Das Fenster endet mit **Fertig.**, **Fehlgeschlagen.** (und dem Grund im Protokoll) oder **Angehalten.**.
**Weitere Disc brennen** brennt dasselbe Abbild noch einmal auf eine neue Disc.

Ein Brennvorgang dauert, und vielleicht sind Sie inzwischen in einem anderen Fenster: BDStyler macht auf
sich aufmerksam, wenn ein Brennvorgang oder eine Prüfung endet und wenn BDStyler auf Sie wartet: auf eine
Disc oder auf Ihre Zustimmung vor dem Löschen (unter Windows blinkt seine Schaltfläche in der
Taskleiste).

### Eine BD-RE

* Eine neue BD-RE wird zuerst kurz **formatiert**, dann gebrannt.
* Eine BD-RE, die etwas enthält, wird nur mit Ihrem Einverständnis gelöscht: BDStyler fragt **Disc
  löschen?** und nennt, was die Disc enthält.

### Eine DVD (experimentell)

Seit 2.6.0 brennt BDStyler auch beschreibbare DVDs, für eine
[Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell): ein Projekt, dessen **Disc** eine
**DVD-5 AVCHD** oder eine **DVD-9 AVCHD** ist.

> [!WARNING]
> Mit BDStyler wurde noch keine DVD auf einem echten Laufwerk gebrannt: Der DVD-Teil wurde nur mit dem
> simulierten Brenner der Tests ausprobiert. Machen Sie Ihren ersten Versuch mit einer **DVD+RW** oder einer
> **DVD-RW**.

* **Die Discs**: **DVD+R**, **DVD+R DL** und **DVD-R** werden einmal geschrieben und abgeschlossen;
  **DVD+RW** und **DVD-RW** können erneut gebrannt werden. Eine DVD-9 braucht eine **DVD+R DL**: BDStyler
  brennt keine DVD-R DL, auch keine DVD-RAM, keine DVD+RW DL und keine CD (unter macOS, wo
  es die Disc nicht sieht, kann es sie nicht ablehnen).
* **Wiederbeschreibbare DVDs**: Eine neue DVD+RW wird formatiert, während sie beschrieben wird. Eine
  DVD+RW, die Daten enthält, wird überschrieben, und eine DVD-RW, die Daten enthält, wird zuerst gelöscht
  (ein Schnelllöschen), beides nur mit Ihrem Einverständnis (**Disc löschen?**). Eine leere DVD-RW wird wie
  eine DVD-R geschrieben.
* Die Disc wird zurückgelesen und mit dem Abbild verglichen, wie eine Blu-ray-Disc.
* **Das Abbild einer Blu-ray-Disc, auf eine DVD gebrannt, ist keine AVCHD-Disc**, und die meisten Player
  werden es nicht lesen. Das Fenster fragt zuerst (**Eine Blu-ray auf einer DVD?**, **Trotzdem brennen?**),
  und die Befehlszeile gibt dieselbe Warnung aus und macht weiter. Unter macOS, wo BDStyler die Disc nicht
  sehen kann, warnt es nicht. Um eine Disc auf eine DVD zu bringen, kompilieren Sie ein Projekt, dessen Disc
  eine DVD-5 oder eine DVD-9 ist.
* Unter macOS brennt `hdiutil`, wie bei Blu-ray; mit einer DVD wurde das nie ausprobiert, und
  **Automatisch** verlangt dort auch bei einer DVD 2×.

### Warum 2×

Brenner geben Geschwindigkeiten von 4×, 6× oder mehr an. Mit dem Brenner und den Discs, mit denen
BDStyler ausprobiert wurde, schloss die Höchstgeschwindigkeit (6×) die Discs schlecht ab, und drei BD-R,
die mit 4× gebrannt werden sollten, wurden schon beim allerersten Sektor abgewiesen und waren verloren.
Seit Version 1.0 brennt BDStyler deshalb höchstens mit 2×, außer Sie wählen eine andere Geschwindigkeit.
Wählen Sie eine höhere nur, wenn Sie wissen, dass Ihre Discs und Ihr Brenner sie vertragen. (Bei einer DVD
geht **Automatisch** bis 4×, eine Geschwindigkeit, die BDStyler nie ausprobiert hat.)

## Mehrere Kopien brennen

Stellen Sie **Kopien** auf die Zahl der gewünschten Discs ein und klicken Sie auf **Brennen**. BDStyler
brennt die erste, überprüft sie (wenn das Kästchen angehakt ist) und **wirft sie aus**, sagt dann **Legen
Sie die nächste Disc ein: Kopie 2 von 3** und wartet. Nehmen Sie die gebrannte Disc heraus, legen Sie
eine leere ein, schließen Sie das Fach: Der Brennvorgang beginnt **von selbst**, mit derselben
Geschwindigkeit und denselben Optionen, und so weiter bis zur letzten Kopie. Der Titel des Fensters sagt,
welche Kopie gerade gebrannt wird, und das Protokoll vermerkt jede. Am Ende sagt das Fenster **3 Kopien
gebrannt.**

Konnte der Brenner sein Fach nicht öffnen, sagt das Fenster stattdessen **Nehmen Sie die gebrannte Disc
heraus und legen Sie dann die nächste ein**: Nehmen Sie die Disc von Hand heraus.

Während es wartet, ist die Schaltfläche **Kopie 2 von 3 brennen** ausgegraut, und die Schaltfläche
**Serie anhalten** gibt die noch ausstehenden Kopien auf (die schon gebrannten sind gut). Das Schließen
des Fensters tut dasselbe, ohne Rückfrage, da nichts geschrieben wird.

### Woher BDStyler weiß, dass Sie die Disc gewechselt haben

Ein Brenner sagt nie „das ist eine andere Disc“. BDStyler sieht alle zwei Sekunden nach und hält eine
Disc erst dann für die nächste Kopie, wenn es einen **Beweis** hat, dass die Disc seit dem Brennen der
letzten gewechselt wurde:

* der Brenner wurde seitdem irgendwann **leer** gesehen (Fach offen oder keine Disc); oder
* die Disc ist von einer **anderen Marke** als die gerade gebrannte (ihr Medien-Code ist ein anderer).

So wird die Disc, die gerade gebrannt wurde und die Sie sofort wieder einlegen, nie versehentlich noch
einmal gebrannt: Eine abgeschlossene Disc (BD-R, DVD±R) wird als bereits gebrannt abgelehnt, und eine
wiederbeschreibbare, etwa eine BD-RE (die sich löschen ließe), bleibt unberührt, mit dem Text **Die Disc im
Brenner wurde nicht gewechselt**. Öffnen Sie das Fach, nehmen Sie die Disc heraus, legen Sie die nächste
ein.

Daraus folgen drei Grenzen:

* Tauschen Sie die Disc in weniger als zwei Sekunden gegen eine andere **derselben Marke** aus, hat
  BDStyler das Fach nicht offen gesehen und weiß es nicht: Es sagt **Die Disc im Brenner wurde nicht
  gewechselt**, bis es den Brenner leer gesehen hat. Öffnen Sie das Fach, warten Sie einen Moment und
  schließen Sie es mit der neuen Disc.
* **Eine wiederbeschreibbare Disc (BD-RE, DVD±RW), die Sie herausnehmen und wieder einlegen, zählt als
  andere Disc**: Ihr Fach wurde offen gesehen, und nichts auf der Disc sagt, dass sie die gerade gebrannte
  Kopie enthält. Sie wird dann noch einmal mit demselben Abbild geschrieben, nach der üblichen Frage **Disc
  löschen?**. Achten Sie darauf, nicht dieselbe wieder einzulegen.
* Bei einer wiederbeschreibbaren Disc, die Daten enthält, wird wie bei jedem Brennvorgang nachgefragt:
  Antworten Sie **Nein**, und BDStyler lässt die Disc unberührt und wartet weiter auf eine andere; es fragt
  nicht noch einmal zur selben Disc, nur zu einer, die aus dem Brenner war und zurückgekommen ist.

Die übrigen Regeln einer Serie:

* Eine Kopie, die **fehlschlägt** (die Überprüfung findet einen Unterschied, der Brenner antwortet nicht
  mehr, die Disc lässt sich nicht abschließen), beendet die Serie, und das Fenster sagt **Gebrannte
  Kopien: 1 von 3**. Die nächste Disc wird nicht von selbst gebrannt: Sie entscheiden, was zu tun ist.
  Eine Disc, die der Brenner nicht abschließen konnte, zählt nicht als Kopie.
* **Brennvorgang anhalten** während einer Kopie beendet die Serie ebenfalls.
* Der Disc-Ordner wird **einmal** als ISO-Abbild geschrieben, für die erste Kopie, und für die nächsten
  aufbewahrt; es wird gelöscht, wenn die Serie endet, wie auch immer (siehe [Einen Ordner
  brennen](#einen-ordner-brennen)).
* Ihr Brenner, Ihre Geschwindigkeit und das Auswerfen werden von der **ersten** Kopie gemerkt, wie bei
  einem einzelnen Brennvorgang: Das Auswerfen, das eine Serie zwischen zwei Kopien erzwingt, wird nicht
  gespeichert. Die Zahl der Kopien wird nicht gemerkt.
* **Disc überprüfen** wird nicht angeboten, solange die Serie auf ihre nächste Disc wartet.
* **macOS**: Das System sagt nicht, welche Disc es ist, daher kann BDStyler nicht sehen, dass sie
  gewechselt wurde. **Kopien** ist dort ausgegraut: Brennen Sie die Discs einzeln, mit **Weitere Disc
  brennen**.
* Das wurde nur mit dem simulierten Brenner ausprobiert, nicht mit einem echten.

Von der Befehlszeile aus tut
[`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#--copies-several-discs-in-a-row)
dasselbe und hält bei der ersten Kopie an, die fehlschlägt. [Die Brenn-Engine](../../advanced-guide/09-burning-engine.md#between-two-copies)
(auf Englisch) erklärt, warum der Medien-Code allein nicht genügt.

## Eine Disc überprüfen

**Disc überprüfen** liest die Disc, die im Brenner liegt, ab ihrem ersten Sektor und vergleicht sie Byte
für Byte mit dem Abbild, wie die Prüfung, die einen Brennvorgang beendet. **Auf die Disc wird nichts
geschrieben.** Nutzen Sie es, um eine Disc noch einmal anzusehen, Tage später, in einem anderen Brenner,
oder wenn Sie gebrannt haben, ohne **Disc nach dem Brennen überprüfen** anzuhaken.

Die Schaltfläche ist verfügbar, wenn das Fenster ein **ISO-Abbild** enthält und im Brenner eine Disc liegt,
auf der etwas ist: eine BD-R oder eine DVD±R, die gebrannt wurde, oder eine wiederbeschreibbare Disc
(BD-RE, DVD±RW), die nicht leer ist. Sonst ist sie ausgegraut, und ihr Tooltip sagt, warum:

| Was im Brenner liegt | Warum die Schaltfläche ausgegraut ist |
|---|---|
| eine leere Disc | es gibt nichts zu überprüfen |
| keine Disc oder eine Disc, die noch nicht bereit ist | legen Sie die Disc ein oder warten Sie: Der Brenner sieht sie sich gerade an |
| eine Disc einer anderen Art (eine CD, eine DVD-RAM, eine DVD-R DL …) | BDStyler brennt und überprüft nur BD-R, BD-RE, DVD±R (auch DVD+R DL) und DVD±RW |
| ein Disc-Ordner statt eines Abbilds | das Abbild, das gebrannt wurde, wird gelöscht, wenn der Brennvorgang endet, und ein später erneut geschriebenes Abbild ist nicht mit dem ersten identisch (jedes trägt die Zeit seiner Erstellung, auf die Sekunde): Vergleichen Sie eine Disc mit dem ISO-Abbild, oder haken Sie **Disc nach dem Brennen überprüfen** an |
| macOS | macOS liest eine Disc nicht, ohne sie zu brennen |
| eine Serie, die auf ihre nächste Disc wartet | die Schaltfläche ist ausgeblendet: Die nächste Disc ist die zu brennende |

Während der Überprüfung zeigt der Fortschritt, was gelesen wird; **Überprüfung anhalten** hält sie **sofort**
an, ohne Rückfrage, da nichts auf dem Spiel steht, und das Schließen des Fensters tut dasselbe. BDStyler
lässt sich nicht beenden, solange eine Disc überprüft wird, und währenddessen sieht es nicht anderweitig
nach dem Brenner. Am Ende:

* **Disc überprüft: Sie ist mit dem Abbild identisch.** Die Disc wird ausgeworfen, wenn **Disc am Ende
  auswerfen** angehakt ist; sie liegt dann nicht mehr im Brenner.
* Ein **Unterschied** wird mit seinem Sektor genannt (**Die gebrannte Disc weicht bei Sektor 10 vom Abbild
  ab**): Die Disc wird nicht ausgeworfen, sie bleibt liegen, damit Sie sie ansehen können. Eine Disc, die
  sich nicht lesen lässt, sagt, wo.
* Eine **wiederbeschreibbare Disc** (BD-RE, DVD±RW) wird nur auf der Länge des Abbilds verglichen, was
  immer sie sonst enthält, und das Urteil sagt es: **Disc überprüft: Das Abbild (1,80 GB) ist auf der Disc
  identisch vorhanden; die Disc enthält 23,65 GB, der Rest wurde nicht verglichen.** Dieselben Worte gelten
  für jede Disc, die mehr enthält als ihr Abbild (abgesehen vom Auffüllen des letzten Blocks): Bewiesen
  wurde nur das Abbild, nicht, was darauf folgt.

Eine Überprüfung ändert keine Ihrer gemerkten Einstellungen. Es ist dieselbe Prüfung wie [`bdstyler-cli burn
--verify-only`](../../advanced-guide/07-command-line.md#--verify-only-check-a-disc-without-burning) (auf
Englisch) und wurde wie sie nur mit dem simulierten Brenner ausprobiert.

## Einen Ordner brennen

Ein Disc-Ordner, der `BDMV` enthält (der Ordner einer Kompilierung oder jeder auf andere Weise
erstellte Disc-Ordner), lässt sich ohne sein ISO-Abbild brennen: **Brennen** in der Werkzeugleiste
(**Disc-Ordner brennen…**) oder **Datei › Disc-Ordner brennen** fragt nach dem Ordner, und **Disc brennen…**
am Ende einer Kompilierung, die kein ISO-Abbild erstellt hat, brennt den Disc-Ordner, den sie gerade
geschrieben hat. Ein Ordner ohne `BDMV` wird abgelehnt, und das Fenster sagt es.

Das Fenster ist dasselbe, mit **Ordner:** statt **Abbild:** und der Größe des Ordners. Dahinter tut BDStyler
eine Sache mehr:

1. Es schreibt das **ISO-Abbild** des Ordners in ein temporäres Verzeichnis (`bdstyler-image-…`) neben
   dem Ordner, wenn dieser Datenträger Platz hat, sonst in den temporären Ordner des Systems. Der Brenner
   wird noch nicht angerührt, und **Brennvorgang anhalten** hält auch diesen Teil an.
2. Es brennt dieses Abbild und liest die Disc zurück, wie bei jedem Abbild.
3. Es **löscht das Abbild**, wie auch immer es endet: fertig, fehlgeschlagen oder angehalten. Lässt sich
   eine Datei nicht löschen (ein Virenscanner kann sie unter Windows einen Moment festhalten), nennt das
   Fenster sie, damit Sie sie löschen.

Was Sie wissen sollten:

* **Speicherplatz und Zeit.** Das Abbild ist so groß wie das, was die Disc enthält, bis zu 25 GB (oder 50;
  4,7 oder 8,5 GB bei einer DVD): Der Datenträger braucht diesen Platz für die Dauer des Brennvorgangs, und
  bei einer vollen Disc dauert das Schreiben des Abbilds Minuten, bevor der Brenner beginnt. Das Fenster
  sagt, wie viel Platz fehlt, wenn es nicht genug ist.
* **Was die Überprüfung beweist.** Das Zurücklesen vergleicht die Disc mit *diesem Abbild*: Es beweist den
  Brennvorgang, wie bei einem Abbild. Abbilder, die BDStyler zu verschiedenen Zeiten aus demselben Ordner
  schreibt, sind nicht identisch (jedes trägt die Zeit seiner Erstellung, auf die Sekunde), daher lässt
  sich der Ordner später nicht noch einmal mit einer Disc vergleichen, und **eine aus einem Ordner
  gebrannte Disc lässt sich später nicht überprüfen**: **Disc überprüfen** ist bei einem Ordner
  ausgegraut, und
  `bdstyler-cli burn --verify-only` nimmt ein Abbild. Um die Möglichkeit zu behalten, eine Disc später zu
  überprüfen, kompilieren Sie mit ihrem ISO-Abbild und bewahren Sie das Abbild auf.
* **Eine wiederbeschreibbare Disc, die etwas enthält.** BDStyler fragt nach, bevor es sie löscht, *bevor* es
  das Abbild schreibt. Ist das Abbild fertig, sieht es sich die Disc noch einmal an: Wurde inzwischen eine
  andere Disc eingelegt, schreibt es nichts und sagt es; beginnen Sie von vorn.
* **Weitere Disc brennen** schreibt das Abbild für die nächste Disc erneut: Zwei so gebrannte Discs tragen
  dieselben Dateien, sind aber nicht unbedingt Byte für Byte identisch (das Abbild trägt die Zeit seiner
  Erstellung). Für mehrere Kopien eines Abbilds stellen Sie **Kopien** ein oder verwenden
  [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#a-disc-folder-instead-of-an-image)
  (auf Englisch): Das Abbild wird einmal geschrieben, für die erste Kopie, und gelöscht, wenn die Serie
  endet.
* **Systemprogramm…** ist bei einem Ordner aus, da die Programme des Systems ein Abbild nehmen. Kompilieren
  Sie mit dem ISO-Abbild, oder führen Sie `bdstyler-cli burn --system-tool FOLDER` aus, das das Abbild
  neben dem Ordner schreibt und für das Programm aufbewahrt: Sie löschen es danach.
* BDStyler lässt sich nicht beenden, solange das Abbild geschrieben wird, wie auch nicht, solange die Disc
  gebrannt oder überprüft wird.
* Das wurde nur mit dem simulierten Laufwerk ausprobiert: **Noch keine Disc wurde aus einem Ordner auf
  einem echten Brenner gebrannt**, und keine wurde auf einem Player ausprobiert.

## Mit einem anderen Programm

* **Systemprogramm…** im Fenster öffnet das Brennprogramm Ihres Systems mit dem Abbild: den
  **Windows-Brenner für Datenträgerabbilder** unter Windows, **Brasero**, **K3b** oder **Xfburn** unter
  Linux und unter macOS ein Terminalfenster, das brennt, sobald eine Disc im Laufwerk liegt (BDStyler
  fragt vorher). Sie verfolgen das Brennen dann in diesem Programm.
* Jedes Brennprogramm, das ISO-Abbilder auf Blu-ray-Discs (oder auf DVDs, bei einer Disc auf DVD) brennt,
  funktioniert ebenso: Das ISO-Abbild ist ein gewöhnliches.

## Nach dem Brennen

* **Beschriften Sie die Disc** mit einem Stift für Discs. Kleben Sie kein Papieretikett darauf: Es kann
  die Disc im Player aus dem Gleichgewicht bringen.
* **Probieren Sie sie auf Ihrem Player aus**, bevor Sie Kopien brennen: Menüs, jede Schaltfläche,
  Kapitel, Sprachen, Untertitel, die Taste **Top Menu**.
* **Sagen Sie dem BDStyler-Projekt, wie es gelaufen ist**, gut oder schlecht, mit Marke und Modell des
  Players: siehe [Hilfe bekommen](11-troubleshooting.md#hilfe-bekommen). Jede Rückmeldung zu einem neuen
  Player hilft.

Weiter: [Wenn etwas schiefgeht](11-troubleshooting.md).
