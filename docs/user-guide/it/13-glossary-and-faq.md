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
* **CRF**: l'impostazione della qualità video: 19 per **Qualità standard**, 17 per **Alta qualità**. Più
  è bassa, più l'immagine è fine e il file grande.
* **Diagnostica**: la verifica di un disco finito, con verifiche che non dipendono dal modo in cui è stato
  scritto.
* **ffmpeg**, **ffprobe**: i programmi liberi che BDStyler usa per leggere e convertire i video.
* **Fotogrammi al secondo**: il numero di immagini al secondo di un video. Un disco di BDStyler viene
  riprodotto a 23,976.
* **Full HD**: un'immagine di 1920 × 1080 pixel.
* **H.264**: il formato video dei dischi creati da BDStyler, convertito da x264.
* **Immagine ISO**: un unico file che contiene un intero disco, pronto da masterizzare.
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
* **Zone di sicurezza**: le parti dell'immagine che qualsiasi televisore mostra; i bordi possono essere
  tagliati.

## Domande

### BDStyler può creare un DVD?

No: solo Blu-ray. Un lettore DVD non può leggere un Blu-ray.

### BDStyler è gratuito?

Sì. È software libero, con la GNU General Public License (versione 3 o successiva): puoi usarlo,
condividerlo e modificarlo. Non mostra mai pubblicità e non invia mai niente in rete.

### Il mio disco verrà riprodotto su tutti i lettori Blu-ray?

È l'obiettivo, ma non si può ancora promettere: finora un solo lettore (un LG BD350) ha letto i dischi di
BDStyler. I dischi seguono le regole del Blu-ray e vengono verificati da programmi indipendenti. Prova un
disco sul tuo lettore prima di masterizzarne molti, e racconta che cosa vedi.

### Quanto video sta su un disco?

Dipende dai video. Con **Qualità standard**, BDStyler stima la dimensione prima di compilare e la misura
alla fine. Con **Adattato al disco**, la qualità si adatta perché tutto stia sul disco, e le verifiche ti
avvisano quando l'immagine ne risentirebbe.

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
