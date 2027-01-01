# 1. Was BDStyler macht

## Eine Disc mit Menüs

Legen Sie einen gekauften Film in einen Blu-ray-Player: Ein **Menü** erscheint, ein Bild mit
**Schaltflächen** wie „Abspielen“, „Kapitel“ oder „Sprachen“. Mit den Pfeiltasten der Fernbedienung
wandert eine Hervorhebung von Schaltfläche zu Schaltfläche, und **OK** (oder **Enter**) führt aus, was
auf der hervorgehobenen Schaltfläche steht: den Film starten, ein anderes Menü zeigen, die Sprache
wechseln. Während des Films holt die Taste **Top Menu** der Fernbedienung das Hauptmenü zurück.

BDStyler erstellt solche Discs aus Ihren eigenen Videos. Sie:

1. **fügen Ihre Videos hinzu**: Jedes wird zu einem **Titel** der Disc (seit 2.11.0 kann ein Titel auch eine
   [Diashow aus Fotos](05-videos-and-titles.md#foto-diashows-experimentell) sein, experimentell);
2. **gestalten die Menüs** mit der Maus: einen Hintergrund, Texte, Bilder, Formen und Schaltflächen, wie
   auf einer Präsentationsfolie;
3. **legen fest, was jede Schaltfläche tut**: einen Titel abspielen, ihn ab einem Kapitel abspielen, ein
   anderes Menü zeigen, eine Sprache oder Untertitel wählen;
4. **probieren die Disc am Bildschirm aus**, die Tastatur dient als Fernbedienung;
5. lassen BDStyler **die Disc erstellen**: Es wandelt die Videos ins Blu-ray-Format um, zeichnet die
   Menüs, schreibt die Dateien der Disc und prüft sie;
6. **brennen sie** auf eine leere Blu-ray (oder, seit 2.6.0, als Experiment auf eine DVD) und sehen sie sich
   auf Ihrem Player an.

All das erledigt BDStyler auf Ihrem Computer. Es sendet nie etwas über das Netzwerk: Ihre Videos und
Projekte bleiben bei Ihnen.

## Was Sie brauchen

| Was | Wozu | Hinweise |
|---|---|---|
| Einen Computer | um BDStyler auszuführen | Windows 10 oder 11, macOS 13 oder neuer, oder Linux (Ubuntu 22.04 oder Debian 12, oder neuer). Siehe [BDStyler installieren](02-installing.md). |
| **ffmpeg** | die freie Software, mit der BDStyler Videos liest und umwandelt | Nicht in BDStyler enthalten: [Die Installation](02-installing.md#ffmpeg-installieren) dauert ein paar Minuten. |
| Platz auf der Festplatte | die Disc wird auf die Festplatte geschrieben, bevor sie gebrannt wird | Der Disc-Ordner und sein ISO-Abbild sind jeweils so groß wie die Disc (bis zu 25 GB bei einer BD-25), dazu etwas Platz während der Arbeit. Das Fenster **Disc kompilieren** vergleicht, was die Disc brauchen kann, mit dem freien Platz. |
| Ihre Videos | der Inhalt der Disc | Fast alle Videodateien: MP4, MKV, MOV, AVI, M2TS, TS, WMV … Siehe [Videos und Titel](05-videos-and-titles.md). |
| Einen **Blu-ray-Brenner** | um die Disc zu schreiben | Ein Laufwerk, das Blu-rays brennt; ein DVD-Brenner kann das nicht, aber er kann eine [Disc auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell) brennen. Ein externer USB-Brenner genügt. |
| **Leere Discs** | die Discs, die Sie brennen | **BD-R** (einmal beschreibbar) oder **BD-RE** (wiederbeschreibbar), oder eine leere DVD für eine Disc auf DVD. Siehe [welche Disc kaufen](10-burning.md#welche-disc-kaufen). |
| Einen Blu-ray-Player | um das Ergebnis anzusehen | Ein Player fürs Wohnzimmer oder eine Spielkonsole, die Blu-rays abspielt. Für eine Disc auf DVD braucht es zudem einen, der AVCHD-Discs liest; ein DVD-Player kann sie nicht abspielen. |

Ohne Brenner können Sie die Disc trotzdem gestalten und ihr **ISO-Abbild** erstellen (eine einzige
Datei, die die ganze Disc enthält): Brennen Sie es später, auf einem anderen Computer oder mit einem
anderen Programm.

## Was BDStyler nicht macht

* **DVD-Video und CDs**: BDStyler erstellt nicht die DVDs, die DVD-Player lesen, und brennt keine CDs. Auf
  eine DVD bringt es nur eine Disc in hoher Auflösung, für einen Blu-ray-Player (AVCHD, experimentell, seit
  2.6.0: siehe [AVCHD-Discs auf DVD](09-making-the-disc.md#avchd-discs-auf-dvd-experimentell)).
* **4K, HDR oder 3D**: Die Discs sind in Full HD (1920 × 1080 Pixel), dem verbreitetsten Blu-ray-Format,
  das jeder Blu-ray-Player abspielt. Ein 4K-Video wird auf Full HD verkleinert. Als **Experiment** kann
  eine Disc stattdessen 720p sein (1280 × 720 Pixel), ein Format, das BDStyler schreibt, das aber **nur teilweise auf einem
  einzigen Player abgespielt wurde**, mit 50 Bildern pro Sekunde: siehe [Die Disc erstellen](09-making-the-disc.md#kodierung).
* **Gekaufte Discs kopieren**: BDStyler liest nie eine Disc, um sie zu kopieren.
* **Videos schneiden**: Es schneidet, kürzt oder bearbeitet kein Video. Bereiten Sie Ihre Videos zuerst
  in einem Schnittprogramm vor; BDStyler legt nur fest, wo die **Kapitel** liegen.

## Wichtige Begriffe

Diese Wörter begegnen Ihnen in BDStyler und in diesem Handbuch. Das
[Glossar](13-glossary-and-faq.md#glossar) fasst alle zusammen.

* **Projekt**: Ihre Arbeit in BDStyler: die Liste der Videos, die Menüs, die Einstellungen. Es wird in
  einer Datei mit der Endung **.bdstyler** gespeichert. Die Projektdatei enthält die Videos nicht: Sie
  merkt sich, wo sie liegen.
* **Titel**: ein Video der Disc. Ein Film ist ein Titel; jede Folge einer Serie ist ein Titel; jedes
  Extra ist ein Titel. Auch eine Diashow aus Fotos ist ein Titel.
* **Kapitel**: eine Stelle in einem Titel, zu der der Zuschauer springen kann, mit den Tasten **Weiter**
  und **Zurück** der Fernbedienung oder mit einer Menüschaltfläche („Kapitel 3“).
* **Menü**: ein Bildschirm der Disc mit Schaltflächen. Eine Disc kann mehrere Menüs haben: ein
  **Hauptmenü** (beim Start der Disc und mit der Taste **Top Menu** gezeigt), ein Kapitelmenü, ein
  Sprachmenü …
* **Schaltfläche**: ein Teil eines Menüs, den der Zuschauer mit den Pfeiltasten hervorheben und mit
  **OK** bestätigen kann. Eine Schaltfläche hat eine **Aktion**: Was beim Bestätigen geschieht.
* **Tonspur** und **Untertitelspur**: Ein Titel kann mehrere Tonspuren (Deutsch, Englisch …) und mehrere
  Untertitel tragen. Der Zuschauer wählt sie mit der Fernbedienung oder mit Menüschaltflächen.
* **Vorlage**: ein fertiges Projekt: bereits gestaltete Menüs, mit Schaltflächen, die schon mit Titeln
  verknüpft sind, die auf Ihre Videos warten. BDStyler bietet fünfzehn davon, jede in drei Farbvarianten.
* **Kompilieren**: die Disc erstellen: die Videos umwandeln, die Menüs zeichnen und die Dateien der Disc
  auf Ihre Festplatte schreiben. Das dauert, so lange wie die Videos, oder länger.
* **Disc-Ordner** und **ISO-Abbild**: das Ergebnis des Kompilierens. Der Disc-Ordner enthält einen
  Ordner **BDMV**: die Dateien der Blu-ray, genau so, wie sie auf der Disc stehen werden. Das ISO-Abbild
  ist dasselbe in einer einzigen Datei, bereit zum Brennen.
* **Brennen**: das ISO-Abbild oder den Disc-Ordner mit einem Brenner auf eine oder mehrere leere Discs
  schreiben und jede davon überprüfen.
* **BD-R**, **BD-RE**, **BD-25**, **BD-50**: die Arten leerer Blu-ray-Discs: Eine BD-R wird einmal beschrieben,
  eine BD-RE kann gelöscht und neu beschrieben werden; eine BD-25 fasst 25 GB (eine Schicht), eine BD-50
  fasst 50 GB (zwei Schichten).

Weiter: [BDStyler installieren](02-installing.md).
