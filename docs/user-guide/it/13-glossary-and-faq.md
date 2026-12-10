# 13. Glossario e domande

## Glossario

* **16:9**: la forma di un'immagine panoramica, 16 unità di larghezza per 9 di altezza. I menu e i video
  Blu-ray sono 16:9 (1920 × 1080 pixel).
* **AC-3** (Dolby Digital): il formato audio che BDStyler dà alle tracce audio che converte, letto da
  tutti i lettori Blu-ray, in stereo o in 5.1.
* **Analisi**: ciò che BDStyler scopre di un video quando viene aggiunto: durata, immagine, audio,
  sottotitoli, capitoli. È indicata con ✓, ↻, ✗, ? o ○.
* **Attivato**: l'aspetto di un pulsante nel momento in cui si preme **OK**.
* **Azione**: ciò che fa un pulsante quando lo spettatore lo conferma: riprodurre un titolo, mostrare un
  menu, scegliere una traccia audio…
* **BD-25**, **BD-50**: Blu-ray vergini da 25 GB (uno strato) e da 50 GB (due strati).
* **BD-R**: un Blu-ray che si scrive una volta. **BD-RE**: uno che si può cancellare e riscrivere.
* **BDMV**: la cartella che contiene un disco Blu-ray: i suoi video, i suoi menu e le sue playlist.
* **Capitolo**: un punto di un titolo a cui lo spettatore può saltare.
* **Cartella del disco**: la cartella in cui la compilazione scrive il disco (`BDMV` e `CERTIFICATE`).
* **Combinazione di colori**: uno dei tre insiemi di colori di un modello.
* **Compilare**: creare il disco sul disco fisso: convertire i video, disegnare i menu e i sottotitoli,
  scrivere la cartella del disco e l'immagine ISO.
* **Copie**: il numero di dischi masterizzati di seguito a partire da una sola immagine, nella finestra
  **Masterizza il disco** (vedi [Masterizzare più copie](10-burning.md#masterizzare-più-copie)).
* **CRF**: l'impostazione della qualità video: 19 per **Qualità standard**, 17 per **Alta qualità**. Più
  è bassa, più l'immagine è fine e il file grande.
* **Diagnostica**: la verifica di un disco finito, con verifiche che non dipendono dal modo in cui è stato
  scritto.
* **ffmpeg**, **ffprobe**: i programmi liberi che BDStyler usa per leggere e convertire i video.
* **Fotogrammi al secondo**: il numero di immagini al secondo di un video. Un disco di BDStyler viene
  riprodotto a 23,976.
* **Full HD**: un'immagine di 1920 × 1080 pixel.
* **Guida**: una linea attraverso un menu che trascini fuori da un righello, per allineare gli elementi: si
  agganciano a essa. È solo un aiuto dell'editor e non viene masterizzata. Vedi [Righelli e
  guide](06-menus.md#righelli-e-guide).
* **H.264**: il formato video dei dischi creati da BDStyler, convertito da x264.
* **Immagine ISO**: un unico file che contiene un intero disco, pronto da masterizzare.
* **Indicatore delle dimensioni**: il testo e la barra, nella barra di stato e sopra i titoli, che dicono
  quanto può riempirsi il disco. Vedi [L'indicatore delle
  dimensioni](04-the-window.md#lindicatore-delle-dimensioni).
* **Interlacciato**: un vecchio modo di registrare, per mezze immagini, usato dalle vecchie videocamere e
  dalla televisione.
* **libbluray**: una libreria libera che legge i dischi Blu-ray, usata da VLC e dalla diagnostica di
  BDStyler.
* **Masterizzare**: scrivere un'immagine ISO su un disco vergine. **Masterizzatore**: l'unità che lo fa.
* **Menu**: una schermata del disco con dei pulsanti.
* **Menu principale**: il menu mostrato all'avvio del disco e quando lo spettatore preme **Top Menu**.
* **Modalità bozza**: una compilazione rapida che non segue le regole del Blu-ray, solo per prove.
* **Modello**: un progetto già pronto: menu già disegnati, pulsanti già collegati a degli slot.
* **Navigazione**: il pulsante a cui porta ogni freccia del telecomando.
* **Nome del volume**: il nome del disco, che un computer mostra quando il disco viene inserito.
* **PGS**: il formato in immagini dei sottotitoli Blu-ray. BDStyler disegna i sottotitoli di testo in
  PGS.
* **Progetto**: il tuo lavoro in BDStyler, salvato in un file `.bdstyler`.
* **Pulsante**: un elemento di un menu che lo spettatore può evidenziare e confermare.
* **Pulsante predefinito**: il pulsante evidenziato quando compare un menu.
* **Selezionato**: l'aspetto del pulsante evidenziato dalle frecce.
* **Simulazione**: la modalità dell'editor che si comporta come un lettore, con la tastiera come
  telecomando.
* **Slot**: un titolo di un modello che aspetta il suo video.
* **SRT**: il formato di file di sottotitoli più comune, un file di testo con i tempi.
* **Titolo**: un video del disco.
* **Top Menu**: il tasto del telecomando che mostra di nuovo il menu principale.
* **Traccia audio**: una delle tracce audio di un titolo (una lingua, un commento).
* **Traccia di sottotitoli**: uno degli insiemi di sottotitoli di un titolo.
* **UDF**: il file system dei dischi Blu-ray (versione 2.50), quello che contiene l'immagine ISO.
* **Verificare un disco**: rileggere un disco masterizzato in precedenza e confrontarlo con la sua
  immagine, senza scrivere nulla (vedi [Verificare un disco](10-burning.md#verificare-un-disco)).
* **Zone di sicurezza**: le parti dell'immagine che qualsiasi televisore mostra; i bordi possono essere
  tagliati.

## Domande

### BDStyler può creare un DVD?

No: solo Blu-ray. Un lettore DVD non può leggere un Blu-ray.

### BDStyler è gratuito?

Sì. È software libero, con la GNU General Public License (versione 3 o successiva): puoi usarlo,
condividerlo e modificarlo. Non mostra mai pubblicità e non invia mai niente in rete.

### Il mio disco verrà riprodotto su tutti i lettori Blu-ray?

È l'obiettivo, ma non si può ancora promettere: finora solo due lettori (un LG BD350 e un Panasonic
DP-UB150) hanno letto i dischi di BDStyler. I dischi seguono le regole del Blu-ray e vengono verificati da programmi indipendenti. Prova un
disco sul tuo lettore prima di masterizzarne molti, e racconta che cosa vedi.

### Quanto video sta su un disco?

Dipende dai video. Con **Qualità standard**, BDStyler stima la dimensione prima di compilare e la misura
alla fine; l'**indicatore delle dimensioni** mostra la stima mentre lavori. Con **Adattato al disco**, la
qualità si adatta perché tutto stia sul disco, e le verifiche ti avvisano quando l'immagine ne
risentirebbe.

### Perché l'indicatore delle dimensioni è tratteggiato, ambra o «Dimensione sconosciuta»?

* **Tratteggiato** (e «≤»): la dimensione è il massimo che il disco può occupare, perché BDStyler non può
  sapere prima della conversione quanto spazio occupa un video a qualità costante. Conta ogni film alla
  velocità più alta che il Blu-ray consente, quindi il disco reale di solito è molto più piccolo. Con
  **Adattato al disco**, la barra è piena: i video vengono convertiti alla velocità calcolata per
  riempire il disco.
* **Ambra**: la dimensione supera il 90 % del disco scelto, oppure è più di quanto contiene il disco
  scelto ma meno di quanto conterrebbe un BD-50. Non è ancora stato masterizzato nessun disco riempito
  quasi al limite della capacità, quindi tieni un po' di margine. Un video adattato a un disco che
  riempie occupa circa il 97 % del disco, quindi appare ambra: è previsto.
* **Rosso**: nemmeno un BD-50 potrebbe contenerlo.
* **Dimensione sconosciuta**: un video non è stato analizzato, la musica di un menu non ha una durata
  nota, oppure il progetto non si può ancora compilare. Passa il mouse sull'indicatore: il suggerimento
  dice quale.

[L'indicatore delle dimensioni](04-the-window.md#lindicatore-delle-dimensioni) dice di più.

### Posso masterizzare più copie dello stesso disco?

Sì: imposta **Copie** nella finestra **Masterizza il disco**. BDStyler masterizza un disco, lo espelle,
aspetta che tu inserisca il successivo vergine e lo masterizza da solo, fino al numero richiesto. Non
masterizza per sbaglio una seconda volta il disco che ha appena masterizzato (un BD-RE che estrai e rimetti
conta come un altro disco: non rimettere lo stesso). Vedi [Masterizzare più
copie](10-burning.md#masterizzare-più-copie).

### Come verifico un disco masterizzato tempo fa?

Apri la finestra **Masterizza il disco** con la stessa immagine ISO (**File › Masterizza un'immagine
ISO…**), inserisci il disco nel masterizzatore e fai clic su **Verifica un disco**: il disco viene letto e
confrontato con l'immagine, e non viene scritto nulla. Un disco masterizzato da una cartella del disco,
senza un'immagine ISO, non si può verificare più tardi. Vedi [Verificare un
disco](10-burning.md#verificare-un-disco).

### Posso mettere più film su un disco?

Sì: ogni film è un titolo. Fai un menu con un pulsante per ciascuno, oppure parti dal modello **Film ed
extra**.

### Posso fare un disco che avvia subito il film, senza menu?

Sì: parti dal modello **Riproduzione diretta**. Il film inizia appena il disco viene inserito, e il tasto
**Top Menu** mostra il suo menu.

### Posso scegliere il nome del disco?

In BDStyler 1.0 su un computer, il disco si chiama `BDSTYLER` e l'interfaccia non ha ancora
un'impostazione per questo. L'editor Android ce l'ha (**Etichetta del volume**), e la
[guida avanzata](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(in inglese) spiega come cambiarlo nel file del progetto.

### Un menu può mostrare un video di sfondo?

Non ancora: un menu ha uno sfondo fisso (un colore o un'immagine), e può riprodurre musica.

### Posso guardare il disco su un computer?

VLC riproduce i video di una cartella di un disco, di un'immagine ISO o di un disco masterizzato, con le
loro tracce audio e i loro sottotitoli; non gestisce tutti i tipi di menu Blu-ray. I programmi
commerciali di riproduzione Blu-ray mostrano i menu.

### Posso portare il mio progetto su un altro computer?

Sì. Copia la cartella del progetto con i suoi video (tieni i video nella cartella del progetto, o in
cartelle al suo interno). Sull'altro computer, apri il progetto: se un file non viene trovato, BDStyler
propone di cercarlo in una cartella.

### BDStyler ha bisogno di una connessione a internet?

No. I comandi della scheda **Aiuto** aprono pagine nel tuo browser, e questo è tutto.

### I miei video sono in 4K o a 60 fotogrammi al secondo: posso usarli?

Sì: vengono convertiti in Full HD a 23,976 fotogrammi al secondo. L'immagine resta nitida; i movimenti
rapidi possono sembrare un po' meno fluidi rispetto all'originale.

Torna all'[indice](README.md).
