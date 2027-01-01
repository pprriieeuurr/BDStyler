# 1. Che cosa fa BDStyler

## Un disco con i menu

Metti un film comprato in negozio in un lettore Blu-ray: compare un **menu**, un'immagine con dei
**pulsanti** come «Riproduci», «Capitoli» o «Lingue». Le frecce del telecomando spostano un'evidenziazione
da un pulsante all'altro, e **OK** (o **Invio**) fa ciò che dice il pulsante evidenziato: avviare il film,
mostrare un altro menu, cambiare lingua. Durante il film, il tasto **Top Menu** del telecomando riporta al
menu principale.

BDStyler crea dischi come questo a partire dai tuoi video. Tu:

1. **aggiungi i tuoi video**: ognuno diventa un **titolo** del disco (dalla 2.11.0, un titolo può essere
   anche una [presentazione di foto](05-videos-and-titles.md#presentazioni-di-foto-sperimentale),
   sperimentale);
2. **disegni i menu** con il mouse: uno sfondo, testi, immagini, forme e pulsanti, come in una
   diapositiva di una presentazione;
3. **dici che cosa fa ogni pulsante**: riprodurre un titolo, riprodurlo da un capitolo, mostrare un altro
   menu, scegliere una lingua o dei sottotitoli;
4. **provi il disco sullo schermo**, con la tastiera al posto del telecomando;
5. lasci che BDStyler **crei il disco**: converte i video nel formato Blu-ray, disegna i menu, scrive i
   file del disco e li verifica;
6. **lo masterizzi** su un Blu-ray vergine (o, dalla 2.6.0, su un DVD, come esperimento) e lo guardi sul
   tuo lettore.

BDStyler fa tutto questo sul tuo computer. Non invia mai nulla in rete: i tuoi video e i tuoi progetti
restano a casa tua.

## Che cosa ti serve

| Che cosa | Perché | Note |
|---|---|---|
| Un computer | per far funzionare BDStyler | Windows 10 o 11, macOS 13 o successivo, oppure Linux (Ubuntu 22.04 o Debian 12, o successivi). Vedi [Installare BDStyler](02-installing.md). |
| **ffmpeg** | il programma libero che BDStyler usa per leggere e convertire i video | Non è incluso in BDStyler: [installarlo](02-installing.md#installare-ffmpeg) richiede pochi minuti. |
| Spazio sul disco fisso | il disco viene scritto sul disco fisso prima di essere masterizzato | La cartella del disco e la sua immagine ISO occupano ciascuna la dimensione del disco (fino a 25 GB per un BD-25), più un po' di spazio durante il lavoro. La finestra **Compila il disco** confronta ciò di cui il disco può avere bisogno con lo spazio libero. |
| I tuoi video | il contenuto del disco | Quasi tutti i file video: MP4, MKV, MOV, AVI, M2TS, TS, WMV… Vedi [Video e titoli](05-videos-and-titles.md). |
| Un **masterizzatore Blu-ray** | per scrivere il disco | Un'unità che masterizza i Blu-ray; un masterizzatore DVD non può farlo, ma può masterizzare un [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale). Va bene un masterizzatore esterno USB. |
| **Dischi vergini** | i dischi che masterizzi | **BD-R** (si scrive una volta) o **BD-RE** (riscrivibile), oppure un DVD vergine per un disco su DVD. Vedi [quale disco comprare](10-burning.md#quale-disco-comprare). |
| Un lettore Blu-ray | per guardare il risultato | Un lettore da salotto, o una console per videogiochi che legge i Blu-ray. Per un disco su DVD deve anche leggere i dischi AVCHD; un lettore DVD non può riprodurlo. |

Senza masterizzatore puoi comunque progettare il disco e crearne l'**immagine ISO** (un unico file che
contiene tutto il disco): masterizzala più tardi, su un altro computer o con un altro programma.

## Che cosa BDStyler non fa

* **DVD-Video e CD**: BDStyler non crea i DVD che leggono i lettori DVD, e non masterizza CD. Su un DVD può
  mettere solo un disco in alta definizione, per un lettore Blu-ray (AVCHD, sperimentale, dalla 2.6.0: vedi
  [Dischi AVCHD su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale)).
* **4K, HDR o 3D**: i dischi sono in Full HD (1920 × 1080 pixel), il formato Blu-ray più diffuso, che
  qualsiasi lettore Blu-ray legge. Un video 4K viene ridotto a Full HD. Come **esperimento**, un disco può
  essere invece 720p (1280 × 720 pixel), un formato che BDStyler scrive ma che è stato **riprodotto in parte
  su un solo lettore**, a 50 immagini al secondo: vedi [Creare il disco](09-making-the-disc.md#codifica).
* **Copiare dischi commerciali**: BDStyler non legge mai un disco per copiarlo.
* **Montare video**: non taglia, non accorcia e non ritocca nessun video. Prepara prima i tuoi video in un
  programma di montaggio; BDStyler stabilisce solo dove sono i **capitoli**.

## Le parole da conoscere

Incontrerai queste parole in BDStyler e in questa guida. Il [glossario](13-glossary-and-faq.md#glossario)
le raccoglie tutte.

* **Progetto**: il tuo lavoro in BDStyler: l'elenco dei video, i menu, le impostazioni. Viene salvato in
  un file il cui nome termina con **.bdstyler**. Il file del progetto non contiene i video: ricorda dove
  si trovano.
* **Titolo**: un video del disco. Un film è un titolo; ogni episodio di una serie è un titolo; ogni
  contenuto extra è un titolo. Anche una presentazione di foto è un titolo.
* **Capitolo**: un punto di un titolo a cui lo spettatore può saltare, con i tasti **Successivo** e
  **Precedente** del telecomando o con un pulsante di un menu («Capitolo 3»).
* **Menu**: una schermata del disco, con dei pulsanti. Un disco può avere più menu: un **menu
  principale** (mostrato all'avvio del disco e dal tasto **Top Menu**), un menu dei capitoli, un menu
  delle lingue…
* **Pulsante**: una parte di un menu che lo spettatore può evidenziare con le frecce e confermare con
  **OK**. Un pulsante ha un'**azione**: ciò che succede quando viene confermato.
* **Traccia audio** e **traccia di sottotitoli**: un titolo può contenere più colonne sonore (italiano,
  inglese…) e più sottotitoli. Lo spettatore li sceglie con il telecomando o con i pulsanti di un menu.
* **Modello**: un progetto già pronto: menu già disegnati, con pulsanti già collegati a titoli che
  aspettano i tuoi video. BDStyler ne offre quindici, ciascuno in tre combinazioni di colori.
* **Compilare**: creare il disco: convertire i video, disegnare i menu e scrivere i file del disco sul tuo
  disco fisso. Richiede tempo, quanto durano i video o di più.
* **Cartella del disco** e **immagine ISO**: ciò che produce la compilazione. La cartella del disco
  contiene una cartella **BDMV**: i file del Blu-ray, esattamente come saranno sul disco. L'immagine ISO
  è la stessa cosa riunita in un unico file, pronto da masterizzare.
* **Masterizzare**: scrivere l'immagine ISO, o la cartella del disco, su un disco vergine o su più dischi con
  un masterizzatore, e verificare ciascuno.
* **BD-R**, **BD-RE**, **BD-25**, **BD-50**: i tipi di Blu-ray vergini: un BD-R si scrive una volta, un
  BD-RE si può cancellare e riscrivere; un BD-25 contiene 25 GB (uno strato), un BD-50 contiene 50 GB (due
  strati).

Avanti: [Installare BDStyler](02-installing.md).
