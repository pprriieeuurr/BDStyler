# 2. Installare BDStyler

L'installazione ha due parti: **BDStyler** stesso e poi **ffmpeg**, il programma video libero che
BDStyler usa e che non è incluso.

## Scaricare BDStyler

Apri l'[ultima versione](https://github.com/pprriieeuurr/BDStyler/releases/latest) e, sotto **Assets**,
scarica il file adatto al tuo computer:

| Il tuo computer | Programma di installazione (consigliato) | Portatile (niente da installare) |
|---|---|---|
| Windows 10 (1809 o successivo) o 11, la maggior parte dei PC (x64) | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 su Arm (PC Snapdragon…) | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| Mac con chip Apple (M1 e successivi), macOS 13 o successivo | `BDStyler-<version>-macos-arm64.dmg` | |
| Mac con processore Intel, macOS 13 o successivo | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64: Ubuntu 22.04 o Debian 12, o successivi | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64: Ubuntu 24.04 o Debian 13, o successivi | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |
| Android 8 o successivo (arm64) | `BDStyler-<version>-android-arm64.apk` | vedi [BDStyler su Android](12-android.md) |

`<version>` è il numero della versione, come `1.0.0` o `2.0.0b1` (che il nome del pacchetto Debian scrive
`2.0.0.b1`). Non sai quale Windows hai? Apri **Impostazioni › Sistema › Informazioni su**: «Tipo sistema»
indica «processore basato su x64» o «processore basato su ARM».

> [!NOTE]
> **Arrivi dalla versione 1?** La versione 2.0 si installa sopra, la sostituisce e ne conserva le
> preferenze. Un progetto salvato con essa ha un formato più recente di quello che la versione 1 sa
> leggere: conserva una copia dei progetti che vuoi ancora aprire lì.

> [!TIP]
> `SHA256SUMS.txt`, nello stesso elenco, riporta un'impronta di ogni file. Verificarla è facoltativo;
> dimostra che il file scaricato è proprio quello pubblicato. Su Windows, in PowerShell:
> `Get-FileHash .\BDStyler-1.0.0-windows-x64-setup.exe` mostra l'impronta da confrontare.

## Windows

**Con il programma di installazione**: fai doppio clic sul file `…-setup.exe`. Chiede se installare
BDStyler solo per te (senza diritti di amministratore) o per tutti gli utenti del computer, e se i
progetti `.bdstyler` e i modelli `.bdtemplate` devono aprirsi con BDStyler. BDStyler compare poi nel menu
Start.

**Versione portatile**: estrai il file `…-portable.zip` dove vuoi (una cartella dei tuoi documenti, una
chiavetta USB), poi avvia `BDStyler.exe` nella cartella estratta.

**«Windows ha protetto il PC»**: BDStyler non è firmato con un certificato di editore, che costa ogni
anno. Windows SmartScreen ti avvisa quindi la prima volta: fai clic su **Ulteriori informazioni**, poi su
**Esegui comunque**.

**Controllo intelligente delle app**: su un computer in cui è attivo (Windows 11, **Sicurezza di Windows ›
Controllo app e browser**), Windows rifiuta i programmi non firmati e non offre eccezioni. BDStyler si può
allora [installare solo dal codice sorgente](../../../README.md#installation-from-source) (in inglese), il
che richiede Python.

## macOS

Apri il file `.dmg` e trascina **BDStyler** in **Applicazioni**. Alla prima apertura macOS rifiuta
(«Apple non è in grado di verificare…»): apri **Impostazioni di Sistema › Privacy e sicurezza**, scorri
fino al messaggio che riguarda BDStyler e fai clic su **Apri comunque**. Va fatto una sola volta.

## Linux

**Debian, Ubuntu e derivate**: in un terminale, nella cartella del file scaricato:

```bash
sudo apt install ./bdstyler_1.0.0_amd64.deb ffmpeg
```

Il comando installa anche ffmpeg, mette BDStyler nel menu delle applicazioni e aggiunge i comandi `bdstyler`
e `bdstyler-cli`. Il tuo gestore di file apre poi i file `.bdstyler` e `.bdtemplate` con BDStyler.

**Altre distribuzioni**: estrai l'archivio `.tar.gz` e avvia `BDStyler/BDStyler`. Il programma usa le
librerie grafiche del tuo desktop (OpenGL, EGL, X11 o Wayland).

> [!WARNING]
> **Su un Linux recente, un passo in più.** Sulla maggior parte dei sistemi usciti dopo Ubuntu 22.04 e
> Debian 12 (Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora, Arch…), BDStyler non riesce a usare l'ffmpeg
> del sistema, perché gli passa le proprie librerie, che sono più vecchie. I video mostrano **? non
> analizzato**, e **Verifica**, nelle preferenze, risponde per esempio **✗ ffmpeg: non riuscito (codice
> 1)**. In attesa che una nuova versione corregga questo difetto, copia questo comando, incollalo in un
> terminale e premi **Invio**:
>
> ```bash
> mkdir -p ~/bdstyler-ffmpeg; printf '#!/bin/sh\nunset LD_LIBRARY_PATH\nexec /usr/bin/${0##*/} "$@"\n' | tee ~/bdstyler-ffmpeg/ffmpeg > ~/bdstyler-ffmpeg/ffprobe; chmod +x ~/bdstyler-ffmpeg/*
> ```
>
> Il comando crea nella tua cartella personale una cartella chiamata `bdstyler-ffmpeg`, con due piccoli file
> che avviano l'ffmpeg del sistema senza le librerie di BDStyler. Scegli quella cartella nelle preferenze,
> come spiega [Indicare a BDStyler dove si trova ffmpeg](#indicare-a-bdstyler-dove-si-trova-ffmpeg). Se hai
> già aggiunto dei video, seleziona ogni titolo e fai clic su **Analizza di nuovo** nella scheda **Titolo**.
> Su un computer Arm, Ubuntu da 24.04 a 26.04, Debian 13 e Fedora 45 non hanno bisogno di questo passo; dove
> non serve, non cambia nulla.

## Installare ffmpeg

BDStyler ha bisogno di **ffmpeg** e di **ffprobe** (vengono insieme), compilati con il codificatore
**libx264**. Le versioni comuni lo hanno.

### Su Windows

Il modo più semplice, se il tuo Windows ha **winget** (Windows 11 e i Windows 10 recenti lo hanno): apri
**PowerShell** o il **Terminale** e digita:

```powershell
winget install Gyan.FFmpeg
```

Altrimenti scarica una versione già pronta dalla [pagina di download di
ffmpeg](https://ffmpeg.org/download.html) (sezione «Windows EXE Files»), per esempio un file zip «release
essentials» o «full», ed estrailo in una cartella che resterà al suo posto, come `C:\ffmpeg`. Su Windows
su Arm funziona anche una versione x64: Windows la esegue tramite emulazione.

### Su macOS

Con [Homebrew](https://brew.sh): `brew install ffmpeg`. I programmi avviati dal Dock non vedono le
cartelle del Terminale: indica quindi a BDStyler dove si trova ffmpeg (sezione seguente):
`/opt/homebrew/bin` su un Mac con chip Apple, `/usr/local/bin` su un Mac Intel. Nella finestra di scelta
della cartella, **Cmd+Maiusc+G** permette di digitare il percorso.

### Su Linux

Il comando indicato più in alto, nella sezione [Linux](#linux), installa ffmpeg insieme a BDStyler.
Altrimenti: `sudo apt install ffmpeg`, o il pacchetto della tua distribuzione. Su un Linux recente serve
anche il passo in più descritto in quella sezione. Su Fedora prendi il [pacchetto ffmpeg completo fornito da
RPM Fusion](https://rpmfusion.org/Howto/Multimedia): il pacchetto di Fedora, `ffmpeg-free`, non ha libx264.

### Indicare a BDStyler dove si trova ffmpeg

Se ffmpeg è «nel PATH» (l'elenco delle cartelle in cui il sistema cerca i programmi, di cui si occupano
winget e apt), BDStyler lo trova da solo. Altrimenti, o per esserne sicuro:

1. Avvia BDStyler e apri **File › Preferenze**.
2. In **Cartella di ffmpeg e ffprobe**, fai clic su **Sfoglia…** e scegli la cartella che contiene
   `ffmpeg` (`ffmpeg.exe` su Windows). Basta la cartella di un archivio estratto: BDStyler guarda da solo
   nella sua cartella `bin`.
3. Fai clic su **Verifica**. Dovresti leggere due righe che iniziano con ✓, come
   **✓ ffmpeg, con libx264 — C:\ffmpeg\bin\ffmpeg.exe**. Una riga che inizia con ✗ dice che cosa non va.
4. Fai clic su **OK**.

Lasciare il campo vuoto significa: usare l'ffmpeg del PATH.

> [!NOTE]
> La **diagnostica** di un disco ([Creare il disco](09-making-the-disc.md#verificare-il-disco)) può anche
> aprire il disco con **libbluray**, la libreria che usano molti lettori e VLC, se l'ffprobe che hai
> installato la include (molte versioni complete la includono). Altrimenti la diagnostica lo segnala e fa
> tutto il resto.

## Il primo avvio

Al primo avvio, BDStyler mostra la sua [vista File](04-the-window.md#la-vista-file): una pagina **Home**
con i primi modelli e, più avanti, i tuoi progetti recenti. [Il tuo primo disco](03-first-disc.md) parte
da lì.

Le **Preferenze** (**File › Preferenze**) contengono anche:

* **Aspetto**: **Come il sistema** (predefinito), che prende la modalità chiara o scura del sistema e
  cambia con essa, **Scuro** o **Chiaro**. Lo cambia anche **Visualizza › Aspetto**, in basso nella
  finestra.
* **Colore principale**: il colore della finestra di BDStyler, mai quello del tuo disco; ne vengono
  proposti otto, e **Altro…** ne accetta qualsiasi altro. Lo cambia anche **Visualizza › Colore
  principale**, in basso nella finestra.
* **Usa la barra del titolo del sistema** (solo su Windows): mantiene la barra del titolo di Windows al
  posto di quella che disegna BDStyler. Si applica dal successivo avvio di BDStyler.
* **Lingua dell'interfaccia**: **Automatica (lingua del sistema)**, inglese, francese, tedesco, spagnolo o
  italiano. La nuova lingua si applica al successivo avvio di BDStyler.

## Aggiornare e disinstallare

**Aggiornare**: **Ultima versione online**, nella pagina **Aiuto** della vista File, apre la pagina della
versione più recente; confronta il suo numero con la versione scritta in quella pagina **Aiuto**. BDStyler
non controlla mai da solo, perché non va mai in rete. Installa la nuova versione sopra la vecchia: le tue
preferenze, i tuoi modelli e i tuoi progetti restano.

**Disinstallare**: come qualsiasi programma del tuo sistema (su Windows: **Impostazioni › App**).
BDStyler conserva le sue preferenze, il suo registro e i tuoi modelli in una cartella sua, che la
disinstallazione lascia al suo posto:

| Sistema | Cartella |
|---|---|
| Windows | `%APPDATA%\BDStyler` (digitalo nella barra degli indirizzi di Esplora file) |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler` |

Eliminala anche se non vuoi lasciare tracce. I tuoi progetti e i tuoi dischi sono dove li hai salvati.

Avanti: [Il tuo primo disco, passo dopo passo](03-first-disc.md).
