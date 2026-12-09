# 10. Brennen

Beim Brennen wird das ISO-Abbild auf eine leere Disc geschrieben. BDStyler brennt es selbst, prüft die
Disc, indem es sie vollständig zurückliest, und wirft sie aus.

> [!IMPORTANT]
> Das Brennen mit BDStyler wurde unter **Windows** ausprobiert, mit **einem einzigen** Brenner (einem
> externen USB-Brenner LG BU40N) und Discs mit 25 GB. Unter macOS und Linux hatte es noch nie mit einem
> echten Brenner zu tun: Dort ziehen Sie vielleicht das [Brennprogramm Ihres
> Systems](#mit-einem-anderen-programm) vor.

## Welche Disc kaufen?

| Disc | Beschreibbar | Geeignet für |
|---|---|---|
| **BD-R** 25 GB | einmal, endgültig | die endgültige Disc: die günstigste, von jedem Blu-ray-Player gelesen |
| **BD-RE** 25 GB | immer wieder (sie wird zuerst gelöscht) | Versuche: brennen, ansehen, korrigieren, auf dieselbe Disc neu brennen |
| BD-R oder BD-RE 50 GB („DL“, zwei Schichten) | | lange Videos; BDStyler hat noch keine gebrannt |

* **Beginnen Sie mit einer BD-RE**, solange Sie lernen: Ein Fehler kostet nichts.
* Ziehen Sie gewöhnliche BD-R den „LTH“-Discs vor (als günstigere „Low To High“-Discs verkauft): Manche
  Player lesen sie nicht.
* Die Discs, mit denen BDStyler ausprobiert wurde, tragen den Medien-Code `CMCMAG-BA5` (BD-R mit 25 GB)
  und sein BD-RE-Gegenstück, hergestellt von CMC Magnetics und unter mehreren Marken verkauft.

## Der Brenner

Jeder Blu-ray-Brenner (ein „BD-RE-Laufwerk“, intern oder USB) sollte genügen; ein DVD-Brenner kann keine
Blu-rays brennen.

* Schließen Sie einen USB-Brenner direkt am Computer an, nicht über einen Hub, und mit eigenem Netzteil,
  falls er eines hat.
* Schließen Sie bei einem Laptop das Ladegerät an und sorgen Sie dafür, dass der Computer während des
  Brennens nicht in den Ruhezustand wechselt.

## Das Fenster Disc brennen

Öffnen Sie es mit **Disc brennen…** am Ende einer Kompilierung, mit **Disc › Brennen** oder mit **Datei ›
ISO-Abbild brennen**, um ein früher erstelltes Abbild zu brennen.

![Das Fenster Disc brennen beim Schreiben: der Brenner und seine leere BD-R, die Geschwindigkeit, die Überprüfung und das Auswerfen, der Fortschritt und das Protokoll](../../images/burn-dialog.png)

* **Abbild**: das zu brennende ISO-Abbild und seine Größe.
* **Brenner**: die Brenner des Computers. **Aktualisieren** sucht sie erneut, etwa nachdem Sie einen
  angeschlossen haben.
* **Disc**: was im gewählten Brenner liegt, alle zwei Sekunden geprüft: Legen Sie eine Disc ein, und das
  Fenster bemerkt sie von selbst. Es sagt, ob die Disc gebrannt werden kann, und wenn nicht, warum.
* **Geschwindigkeit**: **Automatisch** ist die schnellste Geschwindigkeit bis 2×, die sicherste. Die
  anderen sind die, die der Brenner für diese Disc angibt.
* **Disc nach dem Brennen überprüfen**: Die Disc wird vollständig zurückgelesen und Byte für Byte mit dem
  Abbild verglichen. Lassen Sie das an: Es ist der einzige Beweis, dass die Disc in Ordnung ist.
* **Disc am Ende auswerfen**.

Klicken Sie auf **Brennen**. BDStyler übernimmt den Brenner (andere Programme können ihn währenddessen
nicht nutzen), schreibt das Abbild, schließt eine BD-R ab, liest die ganze Disc zurück und wirft sie aus.

* Das erste Megabyte kann eine halbe Minute dauern: Der Brenner stellt seinen Laser auf die Disc ein.
* Bei 2× dauert das Schreiben einer vollen BD-R mit 25 GB etwa 45 Minuten, danach liest die Überprüfung
  sie erneut. Eine BD-RE wird etwa halb so schnell geschrieben.
* **Brennvorgang anhalten** hält ihn an. Eine BD-R, deren Schreiben begonnen hatte, ist verloren; eine
  BD-RE kann erneut gebrannt werden.
* BDStyler lässt sich nicht beenden, solange eine Disc gebrannt wird.

Das Fenster endet mit **Fertig.**, **Fehlgeschlagen.** (und dem Grund im Protokoll) oder **Angehalten.**.
**Weitere Disc brennen** brennt dasselbe Abbild noch einmal auf eine neue Disc.

### Eine BD-RE

* Eine neue BD-RE wird zuerst kurz **formatiert**, dann gebrannt.
* Eine BD-RE, die etwas enthält, wird nur mit Ihrem Einverständnis gelöscht: BDStyler fragt **Disc
  löschen?** und nennt, was die Disc enthält.

### Warum 2×

Brenner geben Geschwindigkeiten von 4×, 6× oder mehr an. Mit dem Brenner und den Discs, mit denen
BDStyler ausprobiert wurde, schloss die Höchstgeschwindigkeit (6×) die Discs schlecht ab, und drei BD-R,
die mit 4× gebrannt werden sollten, wurden schon beim allerersten Sektor abgewiesen und waren verloren.
Seit Version 1.0 brennt BDStyler deshalb höchstens mit 2×, außer Sie wählen eine andere Geschwindigkeit.
Wählen Sie eine höhere nur, wenn Sie wissen, dass Ihre Discs und Ihr Brenner sie vertragen.

## Mit einem anderen Programm

* **Systemprogramm…** im Fenster öffnet das Brennprogramm Ihres Systems mit dem Abbild: den
  **Windows-Brenner für Datenträgerabbilder** unter Windows, **Brasero**, **K3b** oder **Xfburn** unter
  Linux und unter macOS ein Terminalfenster, das brennt, sobald eine Disc im Laufwerk liegt (BDStyler
  fragt vorher). Sie verfolgen das Brennen dann in diesem Programm.
* Jedes Brennprogramm, das ISO-Abbilder auf Blu-ray-Discs brennt, funktioniert ebenso: Das ISO-Abbild
  ist ein gewöhnliches.

## Nach dem Brennen

* **Beschriften Sie die Disc** mit einem Stift für Discs. Kleben Sie kein Papieretikett darauf: Es kann
  die Disc im Player aus dem Gleichgewicht bringen.
* **Probieren Sie sie auf Ihrem Player aus**, bevor Sie Kopien brennen: Menüs, jede Schaltfläche,
  Kapitel, Sprachen, Untertitel, die Taste **Top Menu**.
* **Sagen Sie dem BDStyler-Projekt, wie es gelaufen ist**, gut oder schlecht, mit Marke und Modell des
  Players: siehe [Hilfe bekommen](11-troubleshooting.md#hilfe-bekommen). Jede Rückmeldung zu einem neuen
  Player hilft.

Weiter: [Wenn etwas schiefgeht](11-troubleshooting.md).
