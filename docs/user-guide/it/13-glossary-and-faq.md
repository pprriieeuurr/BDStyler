# 13. Glossario e domande

## Glossario

* **16:9**: la forma di un'immagine panoramica, 16 unità di larghezza per 9 di altezza. I menu e i video
  Blu-ray sono 16:9 (1920 × 1080 pixel).
* **720p**: un'immagine di 1280 × 720 pixel, mostrata intera (non in mezze immagini). BDStyler può fare un
  disco in quel formato, come esperimento: un disco 720p è stato **riprodotto in parte su un solo lettore**, solo a 50 immagini al secondo.
  Vedi [Creare il disco](09-making-the-disc.md#codifica).
* **AC-3** (Dolby Digital): il formato audio che BDStyler dà alle tracce audio che converte, letto da
  tutti i lettori Blu-ray, in stereo o in 5.1.
* **Analisi**: ciò che BDStyler scopre di un video quando viene aggiunto: durata, immagine, audio,
  sottotitoli, capitoli. È indicata con un pallino colorato nel riquadro di sinistra, e con ✓, ↻, ⚠, ✗, ?
  o ○ nella scheda **Titolo**.
* **Attivato**: l'aspetto di un pulsante nel momento in cui si preme **OK**.
* **AVCHD**: un formato di dischi in alta definizione che sta su un DVD, con le immagini e i menu di un
  Blu-ray. BDStyler lo crea quando il disco è un DVD-5 o un DVD-9 (dalla 2.6.0, sperimentale). Richiede un
  lettore Blu-ray che legga i dischi AVCHD; un lettore DVD non può riprodurlo. Vedi
  [Dischi AVCHD su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale).
* **Azione**: ciò che fa un pulsante quando lo spettatore lo conferma: riprodurre un titolo, mostrare un
  menu, scegliere una traccia audio…
* **BD-25**, **BD-50**: Blu-ray vergini da 25 GB (uno strato) e da 50 GB (due strati).
* **BD-R**: un Blu-ray che si scrive una volta. **BD-RE**: uno che si può cancellare e riscrivere.
* **BDMV**: la cartella che contiene un disco Blu-ray (o un disco AVCHD): i suoi video, i suoi menu e le sue
  playlist.
* **Bitrate AC-3**: quanto spazio occupa sul disco una traccia audio convertita, in kilobit al secondo
  (kb/s). **Automatico** è 192 kb/s in stereo e 448 kb/s in 5.1; nella finestra **Compila il disco** puoi
  scegliere da 192 a 640 kb/s. Vedi [Creare il disco](09-making-the-disc.md#codifica).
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
* **DTS**: un formato audio dei cinema e dei dischi Blu-ray, spesso presente in 5.1 nei file video.
  BDStyler lo converte in AC-3 a meno che tu non gli chieda di copiarlo ([Video e
  titoli](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale), sperimentale).
  **DTS-HD High Resolution** e **DTS-HD Master Audio** ne sono forme più ricche, la seconda senza perdita.
* **Durata del menu**: quanto dura il clip di un menu con musica o con un video prima che il lettore lo faccia
  ripartire (dalla 2.8.0). Vedi [La durata di un menu](06-menus.md#la-durata-di-un-menu).
* **DVD-5**, **DVD-9**: le due dimensioni di DVD per cui BDStyler crea dischi AVCHD, 4,7 GB (uno strato) e
  8,5 GB (due strati). I DVD registrabili si scrivono una volta (**DVD+R**, **DVD-R**, **DVD+R DL**) oppure
  si possono cancellare e riscrivere (**DVD+RW**, **DVD-RW**).
* **DVDStyler**: un altro programma libero, che crea DVD. BDStyler può avviare un disco a partire da uno dei
  suoi progetti, un file `.dvds` (sperimentale): vedi [Importare un progetto di
  DVDStyler](04-the-window.md#importare-un-progetto-di-dvdstyler-sperimentale).
* **ffmpeg**, **ffprobe**: i programmi liberi che BDStyler usa per leggere e convertire i video.
* **Formato video**: la dimensione delle immagini del disco, dei suoi film e dei suoi menu: 1080 (Full HD,
  il valore predefinito) o 720p (sperimentale). Si sceglie nella finestra **Compila il disco**, e viene
  conservato nel progetto.
* **Fotogrammi al secondo**: il numero di immagini al secondo di un video. Un disco di BDStyler ha una sola
  frequenza, 23,976 a meno che tu non scelga 25 o 29,97 nella finestra **Compila il disco**; un video a
  un'altra frequenza viene convertito, salvo la copia forzata di un 1080p a 50 o 59,94 su un Blu-ray, fuori dallo standard
  ([Video e titoli](05-videos-and-titles.md#riproduzione)). Vedi [Creare il disco](09-making-the-disc.md#codifica).
* **Full HD**: un'immagine di 1920 × 1080 pixel.
* **Guida**: una linea attraverso un menu che trascini fuori da un righello, per allineare gli elementi: si
  agganciano a essa. È solo un aiuto dell'editor e non viene masterizzata. Vedi [Righelli e
  guide](06-menus.md#righelli-e-guide).
* **H.264**: il formato video dei dischi creati da BDStyler, convertito da x264.
* **Immagine ISO**: un unico file che contiene un intero disco, pronto da masterizzare.
* **Indicatore delle dimensioni**: il testo e la barra, nella barra degli strumenti, che dicono quanto può
  riempirsi il disco. Vedi [L'indicatore delle dimensioni](04-the-window.md#lindicatore-delle-dimensioni).
* **Interlacciato**: un vecchio modo di registrare, per mezze immagini, usato dalle vecchie videocamere e
  dalla televisione. I bordi in movimento mostrano sottili righe (un «pettine») quando le mezze immagini
  vengono mostrate come immagini intere. BDStyler **deinterlaccia** un video così quando lo converte:
  vedi [Video e titoli](05-videos-and-titles.md#riproduzione). Una scelta sperimentale scrive invece un vero
  1080i, fatto di mezze immagini (mantenute dal video, o costruite a partire da un video progressivo al
  doppio della frequenza del disco; riprodotto in parte su un solo lettore per quelle mantenute, non ancora provato su un lettore per quelle costruite).
* **libbluray**: una libreria libera che legge i dischi Blu-ray, usata da VLC e dalla diagnostica di
  BDStyler.
* **Lossless** (senza perdita): un audio che conserva ogni dettaglio della registrazione, al contrario di
  uno **lossy** (con perdita) come AC-3 o AAC, che scarta ciò che l'orecchio nota a malapena per occupare
  meno spazio. TrueHD, FLAC e DTS-HD Master Audio sono senza perdita. Un audio senza perdita occupa molto
  più spazio.
* **LPCM**: l'audio non compresso del Blu-ray. BDStyler può scrivere un audio senza perdita come LPCM
  quando mantieni l'audio originale di una traccia (sperimentale). Una traccia LPCM 5.1 a 48 kHz e 24 bit
  occupa circa 7 Mbit/s.
* **LUFS**: l'unità di sonorità: quanto forte sembra un audio, come lo sente l'orecchio, cosa che l'altezza
  dei suoi picchi non dice. La casella **Normalizza il volume** della finestra **Compila il disco** porta
  ogni audio che BDStyler codifica a -23 LUFS (il livello che EBU R128 raccomanda per un programma). Vedi
  [Creare il disco](09-making-the-disc.md#codifica).
* **Mantieni gli stili**: per una traccia di sottotitoli ASS o SSA (sperimentale), disegnarla con i colori e
  nei punti che il suo script indica invece dell'aspetto del disco. Il contorno resta nero, le lettere sono
  opache, e il testo non va mai più vicino a un bordo di quanto lo siano i margini del disco. Vedi [Video e
  titoli](05-videos-and-titles.md#sottotitoli).
* **Masterizzare**: scrivere un'immagine ISO su un disco vergine. **Masterizzatore**: l'unità che lo fa.
* **Menu**: una schermata del disco con dei pulsanti.
* **Menu a comparsa**: un menu che il tasto **Pop-up** del telecomando apre sopra un titolo mentre viene
  riprodotto, per cambiare la lingua, i sottotitoli, il capitolo o il video (sperimentale). Vedi
  [Video e titoli](05-videos-and-titles.md#menu-a-comparsa).
* **Menu principale**: il menu mostrato all'avvio del disco (a meno che lo avvii un titolo) e quando lo
  spettatore preme **Top Menu**.
* **Modalità bozza**: una compilazione rapida che non segue le regole del Blu-ray, solo per prove.
* **Modello**: un progetto già pronto: menu già disegnati, pulsanti già collegati a degli slot.
* **Navigazione**: il pulsante a cui porta ogni freccia del telecomando.
* **Nome del volume**: il nome del disco, che un computer mostra quando il disco viene inserito.
* **Normalizza il volume**: portare ogni audio che BDStyler codifica allo stesso livello (-23 LUFS), perché
  il volume non salti da un titolo o da un menu al successivo. Disattivato per impostazione predefinita,
  dalla 1.3.0. Vedi [il volume del disco](05-videos-and-titles.md#il-volume-del-disco).
* **PGS**: il formato in immagini dei sottotitoli Blu-ray. BDStyler disegna i sottotitoli di testo in
  PGS, e vi converte i sottotitoli a immagini dei DVD e delle registrazioni televisive (sperimentale).
* **Presentazione (di foto)**: un titolo che mostra delle foto una dopo l'altra, con la musica se vuoi
  (sperimentale). Vedi [Video e titoli](05-videos-and-titles.md#presentazioni-di-foto-sperimentale).
* **Progetto**: il tuo lavoro in BDStyler, salvato in un file `.bdstyler`.
* **Pulsante**: un elemento di un menu che lo spettatore può evidenziare e confermare.
* **Pulsante predefinito**: il pulsante evidenziato quando compare un menu.
* **Riprendi la riproduzione**: l'azione di un pulsante che riprende il video che lo spettatore ha lasciato
  per andare nei menu (sperimentale). Vedi [I pulsanti](07-buttons.md#il-pulsante-riprendi-sperimentale).
* **Selezionato**: l'aspetto del pulsante evidenziato dalle frecce.
* **Sequenza di titoli**: più titoli che un pulsante riproduce uno dopo l'altro. Vedi
  [I pulsanti](07-buttons.md#riprodurre-titoli-di-seguito).
* **Sfasamento (di una traccia di sottotitoli)**: uno spostamento nel tempo di tutta la traccia, in
  millisecondi, dalla 1.5.0: un numero positivo mostra i sottotitoli più tardi, uno negativo prima. Vale
  per ogni tipo di traccia di sottotitoli. Ciò che sposta fuori dal video non viene masterizzato, e il
  registro dice quanto. Non ancora provato su un lettore. Vedi [Video e
  titoli](05-videos-and-titles.md#sottotitoli).
* **Simulazione**: la modalità dell'editor che si comporta come un lettore, con la tastiera come
  telecomando.
* **Slot**: un titolo di un modello che aspetta il suo video.
* **SRT**: il formato di file di sottotitoli più comune, un file di testo con i tempi.
* **ASS, SSA** (SubStation Alpha): un formato di file di sottotitoli con stili, colori e posizioni;
  BDStyler mantiene il testo, il corsivo, il grassetto, la sottolineatura e la posizione in alto, al
  centro o in basso di una riga.
* **WebVTT**: il formato di file di sottotitoli del video sul web, un file di testo con i tempi; BDStyler
  mantiene il testo, il corsivo, il grassetto e la sottolineatura.
* **Sottotitolo forzato**: un sottotitolo che va mostrato anche quando lo spettatore ha disattivato i
  sottotitoli (per esempio le battute in una lingua straniera in un film). BDStyler può contrassegnare una
  traccia come forzata (sperimentale): ogni sua immagine porta l'indicatore Blu-ray che lo segnala. Se un
  lettore la mostra a sottotitoli disattivati non si sa.
* **Titolo**: un video del disco.
* **Top Menu**: il tasto del telecomando che mostra di nuovo il menu principale.
* **Traccia audio**: una delle tracce audio di un titolo (una lingua, un commento).
* **Traccia di sottotitoli**: uno degli insiemi di sottotitoli di un titolo.
* **UDF**: il file system dei dischi Blu-ray e AVCHD (versione 2.50), quello che contiene l'immagine ISO.
* **Verificare un disco**: rileggere un disco masterizzato in precedenza e confrontarlo con la sua
  immagine, senza scrivere nulla (vedi [Verificare un disco](10-burning.md#verificare-un-disco)).
* **Zone di sicurezza**: le parti dell'immagine che qualsiasi televisore mostra; i bordi possono essere
  tagliati.

## Domande

### BDStyler può creare un DVD?

Non un DVD leggibile da un lettore DVD: BDStyler non crea il formato DVD-Video. Dalla 2.6.0 può mettere un
disco in alta definizione su un DVD, nel formato **AVCHD** (sperimentale): scegli **DVD-5 AVCHD** o **DVD-9
AVCHD** in **Disco**, poi masterizza l'immagine su un DVD. Un disco così richiede un lettore Blu-ray che
legga i dischi AVCHD, e nessun lettore è ancora stato provato. Vedi
[Dischi AVCHD su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale).

### Posso usare il mio progetto di DVDStyler?

Sì, dalla 2.11.0, come esperimento: **File › Apri › Importa un progetto di DVDStyler…** crea un progetto di
BDStyler a partire da un file `.dvds`, ed elenca ciò che non ha potuto convertire così com'era. Non è mai
stato provato con un progetto creato da DVDStyler stesso, quindi controlla tutto prima di masterizzare. Vedi
[Importare un progetto di DVDStyler](04-the-window.md#importare-un-progetto-di-dvdstyler-sperimentale).

### BDStyler è gratuito?

Sì. È software libero, con la GNU General Public License (versione 3 o successiva): puoi usarlo,
condividerlo e modificarlo. Non mostra mai pubblicità e non invia mai niente in rete.

### Il mio disco verrà riprodotto su tutti i lettori Blu-ray?

È l'obiettivo, ma non si può ancora promettere: finora solo due lettori (un LG BD350 e un Panasonic
DP-UB150) hanno letto i dischi di BDStyler. I dischi seguono le regole del Blu-ray e vengono verificati da programmi indipendenti. Prova un
disco sul tuo lettore prima di masterizzarne molti, e racconta che cosa vedi. Un disco AVCHD su DVD non è
stato provato su nessun lettore.

### Quanto video sta su un disco?

Dipende dai video. Con **Qualità standard**, BDStyler stima la dimensione prima di compilare e la misura
alla fine; l'**indicatore delle dimensioni** mostra la stima mentre lavori. Con **Adattato al disco**, la
qualità si adatta perché tutto stia sul disco, e le verifiche ti avvisano quando l'immagine ne
risentirebbe. Un DVD contiene molto meno: al bitrate massimo di un disco AVCHD, su un DVD-5 stanno circa 35
minuti di video. Anche un menu con un [video dietro](06-menus.md#un-video-dietro-un-menu) occupa spazio.

### Perché l'indicatore delle dimensioni è tratteggiato, ambra o senza una dimensione?

* **Tratteggiato** (e «≤»): la dimensione è il massimo che il disco può occupare, perché BDStyler non può
  sapere prima della conversione quanto spazio occupa un video a qualità costante. Conta ogni film alla
  velocità più alta che il Blu-ray consente (16 Mbit/s su un DVD), quindi il disco reale di solito è molto
  più piccolo. Con **Adattato al disco**, la barra è piena: i video vengono convertiti alla velocità
  calcolata per riempire il disco.
* **Ambra**: la dimensione supera il 90 % del disco scelto, oppure è più di quanto contiene il disco
  scelto ma meno di quanto conterrebbe un disco a due strati dello stesso tipo (BD-50, DVD-9). Non è ancora
  stato masterizzato nessun disco riempito quasi al limite della capacità, quindi tieni un po' di margine. Un
  video adattato a un disco che riempie occupa circa il 97 % del disco, quindi appare ambra: è previsto.
* **Rosso**: nemmeno un disco a due strati potrebbe contenerlo.
* **— al posto della dimensione**: un video non è stato analizzato, la musica di un menu non ha una durata
  nota, oppure il progetto non si può ancora compilare. Passa il mouse sull'indicatore: il suggerimento
  dice quale.

[L'indicatore delle dimensioni](04-the-window.md#lindicatore-delle-dimensioni) dice di più.

### Posso masterizzare più copie dello stesso disco?

Sì: imposta **Copie** nella finestra **Masterizza il disco**. BDStyler masterizza un disco, lo espelle,
aspetta che tu inserisca il successivo vergine e lo masterizza da solo, fino al numero richiesto. Non
masterizza per sbaglio una seconda volta il disco che ha appena masterizzato (un disco riscrivibile, come un
BD-RE, che estrai e rimetti conta come un altro disco: non rimettere lo stesso). Vedi [Masterizzare più
copie](10-burning.md#masterizzare-più-copie).

### Come verifico un disco masterizzato tempo fa?

Apri la finestra **Masterizza il disco** con la stessa immagine ISO (**File › Masterizza un'immagine
ISO**), inserisci il disco nel masterizzatore e fai clic su **Verifica un disco**: il disco viene letto e
confrontato con l'immagine, e non viene scritto nulla. Un disco masterizzato da una cartella del disco,
senza un'immagine ISO, non si può verificare più tardi. Vedi [Verificare un
disco](10-burning.md#verificare-un-disco).

### Posso mettere più film su un disco?

Sì: ogni film è un titolo. Fai un menu con un pulsante per ciascuno, oppure parti dal modello **Film ed
extra**.

### Un solo pulsante può riprodurre tutti gli episodi di seguito?

Sì, dalla 2.11.0: dagli l'azione [**Riproduci titoli di seguito**](07-buttons.md#riprodurre-titoli-di-seguito).
I modelli **Serie**, **Matrimonio**, **Viaggio** e **Neonato** hanno un pulsante così. Non è ancora stato
provato su un lettore da salotto.

### Posso fare un disco di foto?

Sì, dalla 2.11.0: una [presentazione](05-videos-and-titles.md#presentazioni-di-foto-sperimentale) è un titolo
che mostra le tue foto una dopo l'altra, con la musica se vuoi. È sperimentale: mai provata su un lettore da
salotto.

### Posso fare un disco che avvia subito il film, senza menu?

Sì: parti dal modello **Riproduzione diretta**, oppure spunta **Riproduci all'avvio del disco** sul film di
un progetto qualsiasi ([Video e titoli](05-videos-and-titles.md#riproduzione)). Il film inizia appena il
disco viene inserito, e il tasto **Top Menu** mostra il menu principale.

### Posso fare un disco che riproduce prima un'introduzione e poi mostra il menu?

Sì: aggiungi l'introduzione come titolo, selezionala e spunta **Riproduci all'avvio del disco** nella sua
scheda **Titolo**. Il disco riproduce l'introduzione appena viene inserito, poi mostra il menu
principale, che è ciò che dice **Alla fine** dell'introduzione per impostazione predefinita. Un solo
titolo avvia il disco; togliendo la spunta l'avvio torna al menu principale. Il telecomando non è bloccato
durante l'introduzione, quindi, a seconda del lettore, lo spettatore potrebbe riuscire a saltarla. Nessun
disco che si avvia con un titolo è stato ancora provato su un lettore.

### Posso scegliere il nome del disco?

Su un computer, il disco si chiama `BDSTYLER` (lo mostra **File › Informazioni**) e la finestra non ha
ancora un'impostazione per questo. L'editor Android ce l'ha (**Etichetta del volume**), e la
[guida avanzata](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(in inglese) spiega come cambiarlo nel file del progetto.

### Un menu può mostrare un video di sfondo?

Sì, dalla 2.8.0: scegli **Video in loop** come sfondo del menu. È **sperimentale e non è mai stato provato
su un lettore**. L'audio del video non viene usato: il menu riproduce solo la sua musica. Un menu così occupa
spazio sul disco, e ci vogliono alcuni minuti per crearlo. Vedi
[Un video dietro un menu](06-menus.md#un-video-dietro-un-menu).

### Il tasto Pop-up non fa niente sul mio lettore

* Il tasto funziona solo **durante la riproduzione di un titolo**, e solo di un titolo che ha un
  [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa): il riquadro di sinistra scrive **menu a
  comparsa** sulla sua riga. Al menu serve un pulsante visibile, e il disco deve essere stato compilato dopo
  la creazione del menu.
* Prova gli altri tasti. Molti telecomandi hanno un tasto **Pop-up Menu**; altri hanno un solo tasto per i
  due menu, **TOP MENU / POP-UP MENU**, che apre il menu a comparsa durante la riproduzione del titolo.
* Rileggi le verifiche della finestra **Compila il disco**: dicono quando il menu non ha nessun pulsante
  visibile, e quando un video viene copiato in una dimensione diversa da quella del menu (un lettore può
  allora non mostrare il menu).
* **I menu a comparsa sono sperimentali**: dei programmi li rileggono sui dischi di BDStyler, e **sono
  stati provati su pochissimi lettori**. Se il tuo non mostra niente, o mostra male il menu, per favore
  segnalalo con la marca e il modello del lettore (**Segnala un problema…**, in **File › Aiuto**). Segnalalo
  anche se funziona.

### Posso guardare il disco su un computer?

VLC riproduce i video di una cartella di un disco, di un'immagine ISO o di un disco masterizzato, con le
loro tracce audio e i loro sottotitoli; non gestisce tutti i tipi di menu Blu-ray. I programmi
commerciali di riproduzione Blu-ray mostrano i menu.

### Posso portare il mio progetto su un altro computer?

Sì. Copia la cartella del progetto con i suoi video (tieni i video nella cartella del progetto, o in
cartelle al suo interno). Sull'altro computer, apri il progetto: se un file non viene trovato, BDStyler
propone di cercarlo in una cartella.

### Devo scegliere 1080 o 720p per il formato video?

1080, a meno che tu non abbia un motivo. È il formato di quasi tutti i dischi che sono stati provati, e qualsiasi lettore
Blu-ray lo legge. **Il 720p è sperimentale**: BDStyler scrive un disco così e le verifiche lo rileggono, ma
**un disco 720p è stato riprodotto su un solo lettore, in parte, solo a 50 immagini al secondo** (è
partito e il film è stato riprodotto; nient'altro è stato verificato), quindi nessuno può dire che il tuo si
riprodurrà. Sceglilo per sperimentare, o se una sorgente o un lettore lo richiede, e prova il disco sul
tuo lettore prima di masterizzarne molti. Cambiare il formato nella finestra **Compila il disco** converte
i menu e porta la frequenza dei fotogrammi a quella dello stesso tipo (25 diventa 50, 29,97 diventa 59,94)
in un solo passo che **Ctrl+Z** annulla. Vedi [Creare il disco](09-making-the-disc.md#codifica).

### Perché il mio audio DTS (o TrueHD, o FLAC) viene convertito in Dolby Digital?

Perché è ciò che BDStyler ha sempre fatto, e qualsiasi lettore Blu-ray legge il Dolby Digital (AC-3). Una
traccia DTS o senza perdita viene convertita in AC-3, 5.1 da sei canali in su, stereo sotto, al **Bitrate
AC-3** del disco (192 kb/s in stereo e 448 kb/s in 5.1 a meno che tu non ne scelga un altro). Una parte
della qualità di un audio senza perdita si perde nella conversione.

Per mantenere l'audio, seleziona la traccia nella tabella **Tracce audio** del titolo e scegli **Audio
originale (sperimentale)** in **Audio della traccia selezionata**. Una traccia DTS o TrueHD viene allora
copiata (un TrueHD con un core AC-3 che BDStyler le aggiunge), e un'altra senza perdita viene scritta come
LPCM. È **sperimentale: un solo lettore ha riprodotto un disco fatto
così** (un Panasonic DP-UB150, con una traccia DTS 5.1 e una LPCM 5.1, con l'audio inviato a un
televisore), e il DTS-HD Master Audio non si è potuto nemmeno provare dove viene costruito BDStyler; la
copia di un TrueHD non è stata provata su nessun lettore. Questi
audio occupano molto spazio, che all'immagine allora manca, e l'indicatore delle dimensioni può dire **non
entra** perché lo spazio di una traccia DTS-HD Master Audio o TrueHD è stimato per eccesso. Se il formato Blu-ray
non può portare un audio così com'è (mono, 44,1 kHz, E-AC-3…), viene comunque convertito e la traccia dice
perché. Per un disco su DVD (AVCHD), una traccia DTS viene sempre convertita in AC-3, e una senza perdita
viene scritta come LPCM a 48 kHz al massimo (un TrueHD 7.1 a 24 bit, che l'LPCM non supporta,
diventa AC-3). Vedi
[Video e titoli](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale).

### Perché il mio audio Dolby Digital viene codificato di nuovo quando normalizzo il volume?

Perché un audio che viene **copiato** non si può regolare: i suoi campioni vengono scritti sul disco
esattamente come li ha il file. Con **Normalizza il volume** selezionata nella finestra **Compila il
disco** (dalla 1.3.0), una traccia Dolby Digital (AC-3) che segue le regole, e che BDStyler copierebbe,
viene decodificata, portata a -23 LUFS e codificata di nuovo come AC-3, con una **piccola perdita di
qualità**. Le verifiche nominano ognuna di queste tracce, e il bitrate a cui ciascuna viene codificata.
Deseleziona la casella e la traccia viene di nuovo copiata, come è sempre stato.

Un audio che **mantieni com'è** (l'audio originale di una traccia: DTS, TrueHD, LPCM, o una traccia Dolby Digital
che hai scelto di mantenere) non viene mai toccato, e le verifiche dicono che il disco non è uniforme per
esso. Il livello è stato verificato con una misura software, entro circa 1 LU; non è ancora stato provato
su un lettore. Vedi [il volume del disco](05-videos-and-titles.md#il-volume-del-disco).

### BDStyler ha bisogno di una connessione a internet?

No. I comandi di **Aiuto** aprono pagine nel tuo browser, e questo è tutto.

### I miei video sono in 4K o a 60 fotogrammi al secondo: posso usarli?

Sì: vengono convertiti in Full HD alla frequenza dei fotogrammi del disco, 23,976 fotogrammi al secondo a
meno che tu non ne scelga un'altra. L'immagine resta nitida; i movimenti rapidi possono sembrare un po'
meno fluidi rispetto all'originale. Per i video a 30 o 60 fotogrammi al secondo (o 25 o 50), scegli
**Fotogrammi** 29,97 (o 25) nella finestra **Compila il disco**, che propone la frequenza che si adatta ai
tuoi video: un video a 60 mantiene allora un'immagine su due su un disco a 29,97, in modo regolare, dove ne
mantiene solo due su cinque, in modo irregolare, su un disco a 23,976. Un disco a 25 o 29,97 viene scritto
come 1080i, che è stato riprodotto in parte su un solo lettore
(è partito e il film è stato riprodotto; nient'altro è stato verificato); la scelta sperimentale **1080i nativo** di un
titolo può mantenere lì tutto il movimento di un video a 50 o 60 immagini al secondo (vedi [Video e
titoli](05-videos-and-titles.md#riproduzione)).

Torna all'[indice](README.md).
