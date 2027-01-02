# 5. Video e titoli

Ogni video del disco è un **titolo**. Questo capitolo mostra come aggiungerli e come regolare ciò che lo
spettatore troverà in ciascuno: capitoli, tracce audio e sottotitoli. Un titolo può essere anche una
[presentazione di foto](#presentazioni-di-foto-sperimentale).

## Aggiungere video

* Fai clic su **Aggiungi video** nella barra degli strumenti (o sul pulsante dell'intestazione **Titoli &
  video**, a sinistra), poi scegli uno o più file.
* Oppure trascina i file dal tuo gestore di file e rilasciali nella finestra.

BDStyler accetta i file video comuni: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`, `.m4v`,
`.wmv`, e qualsiasi altro file che ffmpeg legga (scegli **Tutti i file** nella finestra di apertura).

Se il progetto viene da un modello, i video riempiono prima i suoi **slot** (i titoli che aspettano un
video), nell'ordine naturale dei loro nomi di file: `Episodio 2` viene prima di `Episodio 10`. Dai ai tuoi
file dei nomi nell'ordine che vuoi, oppure riempi gli slot uno per uno. I video in più diventano nuovi
titoli, in fondo all'elenco.

### Assegnare o sostituire un video

* Fai doppio clic su uno slot nel riquadro di sinistra, oppure selezionalo e fai clic su **Scegli il
  video…** nella scheda **Titolo** a destra (o fai clic destro sullo slot).
* Per un titolo che ha già un video, il pulsante si chiama **Sostituisci il video…**. Il titolo conserva il
  nome, ciò che viene dopo e i pulsanti che portano a esso.

### Aggiungere uno slot vuoto

Per un [modello tuo](06-menus.md#salvare-i-tuoi-menu-come-modello) con più titoli dei video che hai,
aggiungi tu stesso degli **slot vuoti**: fai clic su **Aggiungi uno slot vuoto**, il pulsante con il
quadrato tratteggiato nell'intestazione **Titoli & video** (o fai clic destro su quell'intestazione e
sceglilo). In fondo all'elenco compare un titolo, chiamato secondo la sua posizione (**Video 3** per il
terzo) e indicato con **(da scegliere)**. Rinominalo nella scheda **Titolo**, poi dagli sul tuo menu un
pulsante che lo riproduca ([I pulsanti](07-buttons.md)): prima di allora nessun pulsante porta a esso. I
video aggiunti dopo riempiono prima gli slot liberi.

### I nomi dei video

Un testo, o un pulsante, può **mostrare il nome di un video**: rinominando il titolo, si riscrive subito. Lo
fanno l'intestazione «Titolo del film» e i pulsanti dei video dei modelli di BDStyler. Per un altro testo o
pulsante, scegli il video in **Nome del video**, nella scheda **Proprietà**. Scrivere a mano un altro testo
scollega il video; **Ctrl+Z** lo ricollega.

I nomi possono venire da un **elenco**: un file di testo semplice (non RTF), un nome per riga, nell'ordine dei
video; una riga vuota mantiene il nome di quel video.

* **Nuovo progetto**: nella pagina **Nuovo**, spunta **Assegna i nomi ai video da un elenco** e scegli il file.
  BDStyler lo ricorda: cambiane il contenuto prima di creare il disco successivo.
* **Progetto aperto**: fai clic sul pulsante dell'elenco, in cima a **Titoli & video** (o fai clic destro su
  quell'intestazione e scegli **Assegna i nomi ai video da un elenco…**). Anche i pulsanti che portavano il
  vecchio nome di un video lo seguono, tranne quelli di un menu a comparsa modificato a mano. **Ctrl+Z**
  annulla tutto.
* Da riga di comando: [`bdstyler-cli new --names`](../../advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos).

### Rimuovere ciò che non serve

* **Rimuovi gli slot vuoti**, un pulsante dell'intestazione **Titoli & video** che compare finché ce ne
  sono di vuoti, rimuove ogni titolo che non ha ancora un video, e i pulsanti che portavano a esso, come pure
  una pagina di video a cui non ne resta nessuno (a meno che senza di essa un menu o un video non sarebbe
  più raggiungibile); un pulsante che portava a una pagina del genere e che sceglie anche una traccia audio o
  di sottotitoli resta, e porta al menu principale. Ciò che
  veniva dopo viene ricollegato: un titolo che passava a uno slot vuoto passa al video successivo che resta,
  o torna al menu, e una [sequenza di titoli](07-buttons.md#riprodurre-titoli-di-seguito) perde gli slot
  vuoti. In una serie di sei episodi di cui ne hai riempiti quattro, **Riproduci tutto** riproduce allora
  quei quattro.
* **Elimina**, nel menu che si apre con un clic destro su un titolo (o il tasto **Canc**), elimina quel
  titolo. I pulsanti che portavano a esso restano senza destinazione: la loro azione si legge **Riproduci
  un titolo (non trovato)** nella scheda **Proprietà**, e sul disco non farebbero nulla. Dai loro un'altra
  azione, oppure eliminali anche loro. Una sequenza di titoli lo perde e basta. Se il titolo avviava il
  disco ([qui sotto](#riproduzione)), il disco torna ad avviarsi dal menu principale.

## Presentazioni di foto (sperimentale)

Un titolo può essere anche una **presentazione**: le tue foto, una dopo l'altra, con la musica se vuoi.
Novità della 2.11.0, **sperimentale: mai provata su un lettore da salotto**.

### Creare una presentazione

* Fai clic destro sull'intestazione **Titoli & video**, a sinistra (o su uno spazio vuoto del suo elenco),
  scegli **Aggiungi presentazione…**, poi scegli le foto. Il comando è anche nella ricerca dei comandi
  (**Alt+Q**, **⌥Q** su un Mac) e nel menu **Titoli** di un Mac; la barra degli strumenti non ha un pulsante
  per questo comando.
* Il titolo viene aggiunto in fondo all'elenco, con il nome **Presentazione**. Le foto sono ordinate in base
  ai loro nomi di file, `IMG_2` prima di `IMG_10`.
* Uno slot di un modello, un titolo ancora senza video, può invece contenere una presentazione: **Scegli le
  foto…**, nella sua scheda **Titolo** o nel menu del clic destro. Conserva il nome, ciò che succede alla sua
  fine e i pulsanti che portano a esso.

BDStyler accetta immagini JPEG, PNG, WebP, BMP, TIFF e GIF (di una GIF o di un PNG animati, solo la prima
immagine; niente WebP animati, niente HEIC). Una foto scattata tenendo la fotocamera in verticale viene
girata nel verso giusto. Una presentazione contiene al massimo 999 foto.

### Le foto, le durate e la musica

Seleziona il titolo: la scheda **Titolo** elenca le foto in **Foto**, con una miniatura e la durata di
ciascuna.

* **Aggiungi…** e **Rimuovi** aggiungono e tolgono foto; le frecce **Sposta su** e **Sposta giù**, o il
  trascinamento di una riga, ne cambiano l'ordine. I file di immagini trascinati dal tuo gestore di file
  vanno dove li rilasci. Nell'elenco funzionano i tasti **Canc** (rimuovi), **Ctrl+↑** e **Ctrl+↓** (sposta,
  **⌘** su un Mac) e **Ctrl+A** (seleziona tutto).
* **Durata**: per quanto tempo viene mostrata ogni foto selezionata, 5 secondi all'inizio, dissolvenze
  comprese. **Applica a tutte le foto** dà quella durata a tutte.
* **Transizione**: **Dissolvenza incrociata** da una foto alla successiva (l'impostazione predefinita), per
  la **Durata della dissolvenza** (1 secondo all'inizio, da 0,2 a 5), oppure **Stacco netto**. Una foto resta
  almeno 1 secondo e almeno il doppio della dissolvenza: BDStyler allunga quelle più brevi, e lo dice.
* **Adattamento**: **Adatta** (predefinito: la foto intera, con bande nere intorno se ha un'altra forma),
  **Riempi (ritaglia)** o **Allunga**.
* **Musica**: **Scegli…** prende un file audio, che si ripete fino alla fine della presentazione e poi si
  spegne in dissolvenza; **Rimuovi** lo toglie. Senza musica, la presentazione è silenziosa.

Ogni modifica è un passo per **Ctrl+Z**. Una foto mancante o illeggibile lo dice nella sua riga.

**Sostituisci con un video…**, nella scheda **Titolo**, sotto **File**, ritrasforma il titolo in un video: dopo
una domanda, rimuove le foto, le loro durate e la musica (**Ctrl+Z** le riporta). Una presentazione non
richiede analisi, e non ha impostazioni di video, deinterlacciamento o tracce audio. I file di sottotitoli e il
menu a comparsa funzionano come con un video.

### Sul disco

* **Ogni foto è un capitolo** (**Foto 1**, **Foto 2**…), così i tasti **Successivo** e **Precedente** del
  telecomando passano da una foto all'altra. Puoi rinominare questi capitoli, ma non aggiungerli, spostarli o
  eliminarli.
* Quando compili, BDStyler crea prima il video della presentazione, poi lo codifica come un video qualsiasi.
  Durante il lavoro, questo occupa un po' di spazio in più nella cartella del disco
  ([Creare il disco](09-making-the-disc.md#compilare)).
* Le verifiche avvisano che la presentazione è sperimentale, e fermano la compilazione se manca una foto o la
  musica (riapri il progetto per cercare i file mancanti in una cartella). Una foto o una musica che non si
  può leggere ferma la compilazione quando BDStyler ci arriva, con un messaggio che dice quale.
* L'applicazione **Android** mostra una presentazione creata su un computer e la compila, ma non può crearne
  una né cambiarne le foto ([su Android](12-android.md)). Un
  [modello](06-menus.md#salvare-i-tuoi-menu-come-modello) creato dal progetto ha al suo posto uno slot video
  vuoto.

## L'analisi di un video

Quando si aggiunge un video, BDStyler lo legge con ffprobe: durata, immagine, tracce audio, sottotitoli e
capitoli. Il risultato compare come un pallino colorato davanti al titolo, nel riquadro di sinistra, e a
parole accanto ad **Analisi** nella scheda **Titolo**:

* **○ video da scegliere** (pallino grigio; ambra per il prossimo slot da riempire): uno slot di un
  modello, ancora senza video.
* **✓ conforme** (pallino verde): l'immagine e il suono seguono già le regole del Blu-ray.
* **↻ da convertire** (pallino ambra): il video verrà convertito durante la creazione del disco. È normale
  per quasi tutti i video: i telefoni, le videocamere e internet usano formati diversi dal Blu-ray.
* **⚠ copia forzata** (pallino ambra): il video viene copiato senza ricodifica anche se non supera i
  controlli di una copia: hai selezionato **Forza la copia** nella scheda **Titolo**.
* **✗ nessuna traccia video** (pallino rosso): il file non contiene immagini, per esempio un file audio.
* **✗ copia forzata impossibile** (pallino rosso): il disco non può accettare quel video così com'è, la
  compilazione si interromperebbe.
* **? non analizzato** (pallino grigio): ffprobe non è riuscito a leggere il file, oppure ffmpeg non viene
  trovato. Il titolo viene aggiunto comunque, e la barra di stato dice che cosa non ha funzionato. Senza
  ffprobe (ffmpeg non installato, o la sua cartella non indicata), una finestra lo dice e propone di aprire
  le **Preferenze**.

Il pallino è rotondo per ✓ e ○ e ha una forma propria per gli altri, così che il colore non sia l'unico
segno: un rombo per ↻, un quadrato per ⚠, un triangolo per ✗ e un trattino per ?. Un titolo contrassegnato
da ↻, ⚠ o ✗ lo dice anche a parole dopo il suo nome, quando il riquadro è abbastanza largo, e lo dice il
suggerimento di ogni titolo.
Punta il titolo per leggere il dettaglio, oppure fai clic su **Rapporto…** nella scheda **Titolo**
(**Rapporto di analisi…** nel menu che si apre con un clic destro sul titolo) per il rapporto completo di
ogni traccia. Per un video che non ha la frequenza dei fotogrammi del disco, il rapporto dice anche che
cosa viene fatto dei suoi fotogrammi (**Fotogrammi: …**, subito sotto la riga del video), e per un video
fatto di mezze immagini se verrà deinterlacciato (**Deinterlacciamento: …**). **Analizza di nuovo** rilegge
il file, dopo averlo sostituito o dopo aver sistemato ffmpeg.

## La scheda Titolo

Seleziona un titolo nel riquadro di sinistra: la scheda **Titolo** del riquadro Proprietà, a destra, mostra
tutto ciò che lo riguarda, in sezioni che si possono ripiegare. Ogni modifica si annulla con **Ctrl+Z**.

![La scheda Titolo: il nome, il file e la sua analisi, se il titolo avvia il disco e che cosa succede alla sua fine, i capitoli e le tracce audio e di sottotitoli](../../images/it/title-panel.webp)

### Nome, file e analisi

* **Nome**: il nome del titolo in BDStyler (nel riquadro di sinistra, nelle azioni dei pulsanti). Lo
  spettatore lo vede solo nei testi che [lo mostrano](#i-nomi-dei-video).
* **File**: il video, con **Scegli il video…** (o **Sostituisci il video…**).
* **Analisi**: il risultato dell'analisi, con **Analizza di nuovo** e **Rapporto…**.

### Riproduzione

* **Riproduci all'avvio del disco**: il disco comincia con questo titolo, prima di qualsiasi menu:
  un'introduzione seguita dal menu, oppure il film stesso. Quando il titolo finisce, il lettore va dove
  dice **Alla fine** (il menu principale, per impostazione predefinita), e il tasto **Top Menu** mostra
  sempre il menu principale. Un solo titolo alla volta avvia il disco: se spunti la casella su un altro
  titolo, l'avvio passa a quello; se la togli, il disco torna ad avviarsi dal menu principale. Il comando
  è anche nel menu del clic destro sul titolo, e il riquadro di sinistra scrive **avvia il disco** sul
  titolo che lo avvia. BDStyler non blocca alcun tasto del telecomando durante quel titolo: a seconda del
  lettore, lo spettatore potrebbe riuscire a saltarlo. **Un disco che si avvia con un titolo non è ancora
  stato provato su un lettore**; anche la simulazione non lo riproduce, perché parte dal menu aperto.
* **Alla fine**: che cosa fa il lettore quando il titolo finisce:
  * **Torna al menu principale** (la scelta abituale);
  * **Menu «…»**: un altro menu, come quello dei capitoli o degli extra;
  * **Riproduci «…»**: un altro titolo, per concatenare gli episodi o i momenti di un matrimonio (un
    pulsante può anche riprodurre più [titoli di seguito](07-buttons.md#riprodurre-titoli-di-seguito),
    senza cambiare ciò che ogni titolo fa alla fine quando è riprodotto da solo);
  * **Interrompi la riproduzione**.
* **Video**: come viene trattata l'immagine.
  * **Automatico (converti se necessario)**: il video viene convertito nel formato Blu-ray. Lascia questa
    opzione.
  * **Ricodifica sempre**: oggi è uguale ad **Automatico**: l'immagine viene sempre convertita.
  * **Copia senza ricodificare (sperimentale)**: un video che è già nel formato Blu-ray del disco viene
    copiato così com'è, senza alcuna perdita e molto più in fretta. BDStyler lo verifica fotogramma per
    fotogramma; se non va bene, viene convertito comunque, con un avviso che dice perché. Dalla versione 1.3.0 di
    BDStyler, i formati che si possono copiare sono i video H.264 che sono:
    * **1920 × 1080, progressivi, a 23,976** fotogrammi al secondo;
    * **1440 × 1080, progressivi, a 23,976**, con pixel segnalati 4:3 (l'immagine viene mostrata in 16:9:
      è così che registrano alcune videocamere);
    * **1920 × 1080, interlacciati, a 25 o 29,97** fotogrammi al secondo, su un disco alla stessa
      frequenza (un vero video interlacciato: le sue mezze immagini vengono mantenute come le ha il file);
    * su un **disco 720p** ([qui sotto](#buono-a-sapersi)), **1280 × 720, progressivi**, alla frequenza del
      disco (23,976, 50 o 59,94).

    Un video di un'altra dimensione, di un'altra frequenza rispetto a quella del disco, o di un altro
    formato rispetto a quello del disco (un video 720p su un disco 1080, o il contrario) viene convertito;
    lo è anche un video a 24 fotogrammi al secondo, una frequenza che la libreria che scrive il disco non
    può dichiarare. Un video codificato in mezze immagini separate (field pictures, una codifica che usano
    alcune videocamere e registrazioni televisive) non viene riconosciuto nemmeno come copiabile. Le
    immagini intere segnalate come interlacciate (alcune videocamere e file televisivi, e ciò che BDStyler
    stesso scrive a 25 e 29,97) invece sì: in 1920 × 1080 a 25 o 29,97, BDStyler legge come sono codificate
    e copia il video come uno interlacciato (un titolo aggiunto con una versione precedente richiede
    **Analizza di nuovo**). Un file di una videocamera o della televisione può non rispettare ogni regola
    della copia: le verifiche di un titolo dicono quale gli manca. **Ogni formato è sperimentale**: un video
    1080p a 23,976 copiato è stato riprodotto da due lettori da salotto, e **nessun altro formato copiato è
    stato ancora provato su alcun lettore**: prova un disco così sul tuo. Per un [disco su
    DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale), non va bene nemmeno un video il cui
    bitrate medio, o il bitrate di picco che annuncia, supera i 16 Mbit/s.

    Un video che non supera i controlli può essere copiato comunque: seleziona **Forza la copia (a proprio
    rischio)**, sotto l'impostazione **Video** (la casella è disponibile finché il titolo è su **Copia senza
    ricodificare**). Conta solo ciò che il disco dichiara: H.264, la dimensione, il tipo di scansione e la
    frequenza di fotogrammi di uno dei formati sopra (con due eccezioni fuori standard, descritte più
    sotto). Il titolo mostra allora **⚠ copia forzata** accanto ad **Analisi**, e nell'elenco **Titoli &
    video** ha un pallino ambra e le stesse parole dopo il suo nome. Se il disco non può accettare il video
    così com'è (un video 720p su un disco 1080, per esempio) o il titolo chiede di convertirlo
    (**Deinterlacciare sempre**), il titolo mostra **✗ copia forzata impossibile** negli stessi posti, con
    un pallino rosso, e il suggerimento dell'elenco dice perché; la compilazione si interrompe subito,
    dicendo perché e che cosa fare (quando il video è nel formato di un altro disco rispetto al tuo, il
    messaggio nomina il disco da scegliere nella finestra di compilazione: un video 1280 × 720 a 50
    fotogrammi al secondo vuole un disco 720p a 50): nessun video viene codificato al posto della copia. Lo
    stesso vale quando l'esame del clip copiato rivela che non si può usare (capitoli sulla stessa immagine
    chiave, una prima immagine che non può diventare IDR). Senza la casella, un video che questo esame
    rifiuta viene ricodificato; il rapporto della compilazione lo dice, e dice anche quando selezionare la
    casella avrebbe mantenuto la copia. **Nessuna copia forzata è stata provata su un lettore.**

    **1080p a 25 o 29,97 fotogrammi al secondo (sperimentale, fuori dallo standard Blu-ray).** Molte
    videocamere, telefoni e programmi di montaggio scrivono H.264 1920 × 1080 in fotogrammi progressivi a 25
    o 29,97. Il Blu-ray prevede queste frequenze solo in 1080i, perciò un video del genere viene normalmente
    convertito. Con **Forza la copia** va così com'è su un disco **1080** alla stessa frequenza (un Blu-ray
    o un DVD): scegli quella frequenza nella finestra di compilazione. Solo i file di quel titolo lo
    dichiarano in 1080p; i menu e gli altri titoli mantengono il 1080i del disco. Un video che il suo file
    chiede di ruotare viene rifiutato. Le verifiche della compilazione lo segnalano. **Nessun lettore è
    stato provato con un disco così, e il tuo può rifiutarsi di riprodurlo**: provane uno su un disco
    riscrivibile prima di masterizzarne diversi.

    **1080p a 50 o 59,94 fotogrammi al secondo (sperimentale, fuori dallo standard Blu-ray).** Molte
    videocamere registrano H.264 progressivo 1920 × 1080 a 50 o 59,94 fotogrammi al secondo (spesso come file
    `.MTS`). Il Blu-ray non prevede il 1080p a queste frequenze, perciò un video del genere viene normalmente
    convertito. Con **Forza la copia** va così com'è su un Blu-ray **1080** (non su un DVD), qualunque sia la frequenza del
    disco. Il video deve essere H.264 (profilo Main o High, 4:2:0 a 8 bit, livello 4.2 al massimo),
    1920 × 1080, progressivo, a una frequenza costante di 50 o 59,94 fotogrammi al secondo (i 60 esatti non
    sono possibili). Inoltre non deve superare in media i 40 Mbit/s di video (i file di alcune fotocamere ne
    hanno 50 e più) né essere un video che il suo file chiede di ruotare, come quello girato con un telefono
    tenuto in verticale: una copia non raddrizza le immagini. In entrambi i casi la compilazione si
    interrompe: lascia la casella non spuntata e un video del genere viene convertito. Solo i file di quel titolo lo
    dichiarano; i menu e gli altri titoli mantengono il formato
    e la frequenza del disco. Le verifiche della compilazione lo segnalano, e il rapporto del titolo dice
    che è fuori standard. **Nessun lettore è stato provato con un disco così, e il tuo può rifiutarsi di riprodurlo**: provane uno
    su un disco riscrivibile (BD-RE) prima di masterizzarne diversi. Un disco 720p non lo accetta.

    Un video che inizia con un'immagine I che non è un'immagine IDR (un film tagliato nel mezzo di un
    gruppo di immagini, come lo lascia uno strumento che taglia senza codificare) non può avviare un disco
    così com'è. Una copia forzata fa di quella prima immagine un'immagine IDR, senza ricodificare nulla:
    la numerazione delle immagini viene riscritta dalla prima fino alla prossima immagine IDR, cioè, per
    la maggior parte di questi film (tagliati da una codifica x264 con GOP aperti), in tutto il video; le
    poche immagini che precedono la prima sullo schermo, al massimo 16, vengono rimosse; le altre immagini
    sono esattamente quelle della sorgente. Non si decodifica né si codifica nulla, ma il video viene
    letto e scritto una volta in più: calcola circa un minuto ogni 3 o 4 GB di video quando viene
    riscritto tutto il video (diversi minuti per un lungometraggio), molto meno quando un'altra immagine
    IDR segue poco dopo l'inizio, e circa dieci secondi in più per la verifica (la decodifica di fino a 15
    secondi del risultato). Finché dura, il passaggio richiede nella cartella di lavoro lo spazio per una
    copia in più del video. Una nota dice quante immagini sono state rimosse e fino a dove è stata
    riscritta la numerazione. Quando non è possibile (la maggior parte dei video in CAVLC, che x264 scrive
    con cabac=0, immagini codificate in campi, o una prima immagine a cui mancano gli insiemi di parametri
    e che una seconda copia del video non può fornire), la compilazione si interrompe e dice perché. Senza
    la casella, un video così viene ricodificato, come prima. **Neanche questo è stato provato su un
    lettore.**
* **Deinterlacciamento**: che cosa si fa di un video filmato in mezze immagini (vecchie videocamere,
  registrazioni televisive, DVD) quando viene convertito.
  * **Automatico (in base all'analisi)**: il video viene deinterlacciato se l'analisi dice che è
    interlacciato, e lasciato com'è altrimenti. Lascia questa opzione. Un film che è stato telecinato (24
    immagini al secondo distribuite su 29,97) non viene riconosciuto. Un video fatto di immagini intere
    che è stato registrato come se fosse interlacciato (alcune videocamere e file televisivi lo fanno,
    «PsF») viene deinterlacciato anch'esso, inutilmente: scegli **Non deinterlacciare** per esso.
  * **Non deinterlacciare**: il video viene convertito com'è; uno interlacciato conserva sottili righe
    orizzontali nei movimenti.
  * **Deinterlacciare sempre**: per un file che l'analisi dice progressivo ma le cui immagini mostrano
    quelle righe. Su un video davvero progressivo, l'immagine perde un po' di nitidezza verticale.
  * **1080i nativo (sperimentale)**: il video viene scritto come vero 1080i, fatto di mezze immagini
    (campi). **Riprodotto in parte su un solo lettore** (a 25 immagini al secondo, con le mezze immagini di
    un video interlacciato mantenute: il disco è partito e il film è stato riprodotto, nient'altro è stato
    verificato), e **non ancora provato su un lettore** a 29,97 né per mezze immagini ricavate da un video
    progressivo, quindi usalo per un disco di prova, non per un disco da cui dipendi. Funziona solo su un disco **1080** a **25 o 29,97 fotogrammi al secondo** (un nuovo
    progetto è un disco 1080 a 23,976: cambialo con **Fotogrammi** nella finestra **Compila il disco**,
    vedi [Creare il disco](09-making-the-disc.md#codifica)), e in uno di due casi. Un video
    **interlacciato** che è già in 1920 × 1080, nei soliti colori 4:2:0, alla stessa frequenza del disco
    (1080i a 25 su un disco a 25, a 29,97 su un disco a 29,97) vede le sue mezze immagini mantenute invece
    di essere deinterlacciate. Un video **progressivo** al doppio della frequenza del disco (50 immagini al
    secondo su un disco a 25, 59,94 o 60 su uno a 29,97) vede ciascuna delle sue immagini trasformata in
    una mezza immagine, così che tutto il suo movimento viene mantenuto; senza questa scelta, metà delle
    sue immagini verrebbe scartata. Altrimenti BDStyler fa come in **Automatico** e le verifiche dicono
    perché (lo stesso vale per un disco 720p, che non ha affatto mezze immagini). Con **Copia senza
    ricodificare**, un video interlacciato che la copia accetta (sopra) viene copiato con le sue mezze
    immagini, che è ciò che questa scelta chiede; un video progressivo che dovrebbe essere intrecciato in
    mezze immagini non si può copiare, e viene convertito.
    La [guida avanzata](../../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental)
    ne dà i dettagli.

  L'immagine mostrata sopra i capitoli è deinterlacciata, o no, come farebbe una codifica del titolo. Un
  video copiato senza ricodifica non passa per nessun filtro, quindi non è deinterlacciato e uno
  interlacciato conserva le sue mezze immagini, qualunque cosa mostri l'immagine sopra i capitoli. Con
  **Deinterlacciare sempre**, BDStyler converte il video invece di copiarlo, e lo dice (per un titolo la cui
  copia è forzata, la compilazione si interrompe invece).

### Menu a comparsa

Un **menu a comparsa** si apre sopra il film mentre viene riprodotto: lo spettatore preme il tasto **Pop-up**
del telecomando, cambia la lingua, i sottotitoli o il capitolo, e il film continua dietro il menu per tutto
quel tempo. Risparmia un passaggio dal menu principale. Ogni titolo ha il suo; durante un titolo che non ce
l'ha, il tasto non fa niente.

> [!WARNING]
> **I menu a comparsa sono sperimentali: sono stati provati su pochissimi lettori.** Dei programmi
> rileggono i dischi e vi trovano il menu che BDStyler ha voluto, il che non dice che cosa ne faccia un
> lettore da salotto. Prova un disco così sul tuo, se puoi su un
> [disco riscrivibile](10-burning.md#quale-disco-comprare), prima di masterizzarne diversi.

* **Crea il menu a comparsa** ne fa uno già pronto e lo apre nell'editor. È una barra scura in fondo
  all'immagine, che contiene:
  * una riga per l'**audio**, se il titolo ha più di una traccia audio sul disco: un pulsante per traccia,
    con il nome della sua lingua;
  * una riga per i **sottotitoli**, se il titolo ne ha sul disco: **Nessuno**, poi un pulsante per traccia;
  * una riga per i **capitoli**, se il titolo ne ha più di uno: un pulsante per capitolo, con il suo numero
    (i primi 60 al massimo);
  * una riga per i **video**, se il disco ne ha altri: un pulsante per video, con il suo nome (se è lungo,
    viene tagliato);
  * **Menu principale**, se il disco ha un menu, **Dall'inizio**, che riproduce di nuovo il titolo dal
    principio, e **Chiudi**.

  Quando non c'è posto per tutti, gli ultimi capitoli o video restano senza pulsante.
* **Modifica il menu a comparsa**, che prende il posto del primo pulsante, apre il menu del titolo
  nell'editor. Si modifica come gli altri: [I menu](06-menus.md#il-menu-a-comparsa-di-un-titolo) dice che
  cosa ha di diverso, e [I pulsanti](07-buttons.md#nel-menu-a-comparsa-di-un-titolo) che cosa fanno i suoi
  pulsanti.
* **Rifai il menu a comparsa** ne mette uno nuovo, già pronto, al suo posto. Serve di rado: finché nel menu
  hai cambiato solo i colori e il contorno e l'ombra delle etichette, segue il titolo da sé (le sue tracce,
  i suoi capitoli, il suo video, e gli altri video del disco, aggiunti, rimossi o rinominati). Un menu che
  hai modificato in altro modo resta come l'hai lasciato: rifarlo lo aggiorna, e ciò che vi avevi modificato
  si perde (**Ctrl+Z** lo fa tornare).
* **Rimuovi il menu a comparsa** lo toglie al titolo, una volta che hai confermato.

Anche il menu del clic destro su un titolo, nel riquadro di sinistra, crea, modifica e rimuove il suo menu a
comparsa, e la riga di un titolo che ne ha uno dice **menu a comparsa**.

Molti telecomandi hanno un solo tasto per i due menu (**TOP MENU / POP-UP MENU**). Durante un titolo che ha
un menu a comparsa, quel tasto lo apre e non va al menu principale: per questo quello già pronto ha un
pulsante **Menu principale**. Se disegni il tuo, tieni un pulsante così.

Un menu a comparsa ha la dimensione delle immagini del disco. Un video che viene **copiato** in un'altra
dimensione (1440 × 1080: vedi **Video**, più sopra) mantiene la sua, e un lettore può allora non mostrare il
menu; le verifiche lo dicono. Rimetti **Video** su **Automatico** per quel titolo.

### Capitoli

L'elenco dei capitoli, ciascuno con il suo istante di inizio e un nome facoltativo. Gli istanti si
scrivono `ore:minuti:secondi.millisecondi`, come `00:05:30.000` per cinque minuti e mezzo.

* Fai clic su un istante o su un nome per modificarlo.
* Digita un istante nel campo sotto l'elenco e fai clic su **Aggiungi**; con il campo vuoto, **Aggiungi**
  mette un capitolo dopo l'ultimo.
* **Elimina**, il pulsante con il cestino, elimina il capitolo selezionato.
* Dalla tastiera, le frecce passano da una cella all'altra, qui come nelle tabelle delle tracce più sotto,
  e **Tab** esce dalla tabella (mentre scrivi in una cella, **Tab** passa alla successiva).

Per creare i capitoli in una volta sola, apri **Crea automaticamente**, sotto quel campo:

* **Crea capitoli** sostituisce tutti i capitoli con uno ogni N minuti (scegli N in **Ogni**).
* **Usa quelli del file** riprende i capitoli che il file video contiene, se ne ha.
* **Importa un file di capitoli…** sostituisce tutti i capitoli con quelli di un file fatto altrove
  ([qui sotto](#file-di-capitoli)).
* **Rileva** cerca nel video stesso i fotogrammi neri, i silenzi o i cambi di scena e sostituisce tutti i
  capitoli con quelli che trova
  ([qui sotto](#rilevare-i-capitoli-dallimmagine-e-dal-suono)).

Due capitoli non possono iniziare nello stesso istante, né dopo la fine del video: BDStyler rifiuta e
dice perché. Fai iniziare il primo capitolo a `00:00:00.000`, all'inizio del video, come si aspettano i
lettori.

Sotto l'elenco, **Genera il menu dei capitoli…** (dalla 2.2.0) crea le pagine di un menu con un pulsante per
ogni capitolo, con i pulsanti **Precedente**, **Successivo** e **Indietro** tra le pagine, così non devi
posizionare i pulsanti uno per uno quando un titolo ha molti capitoli. Chiede quante colonne e quante righe ha
una pagina (3 per 2 per cominciare, al massimo 5 per 4), a quale menu porta **Indietro** (o nessuno: vedi
subito sotto) e, in via sperimentale, se ogni pulsante mostra un'immagine del video (dalla 2.8.0, se vuoi, con il
nome del capitolo [separato dall'immagine](07-buttons.md#il-testo-separato-dallimmagine)); le pagine vengono
aggiunte dopo il tuo ultimo menu, in un solo passo di annullamento, con l'aspetto del tuo menu principale
(compreso il [video dietro](06-menus.md#un-video-dietro-un-menu), se c'è). **Con Indietro, per ora niente
porta a esse**: aggiungi un pulsante **Vai a un menu** verso la prima pagina, nel menu in cui lo vuoi
([Pulsanti](07-buttons.md)). Il pulsante richiede un video con almeno due capitoli; le pagine con
**Indietro** richiedono anche un progetto che abbia un menu. Quando in seguito cambi i capitoli, lo stesso
pulsante diventa **Aggiorna il menu dei capitoli**: aggiunge o toglie i pulsanti e le pagine che i capitoli
richiedono e lascia stare ciò che hai modificato nelle pagine. I controlli prima della compilazione avvisano
quando le pagine non sono aggiornate, e lo stesso comando si trova nel menu del clic destro del titolo, in
**Cerca un comando** e, su un Mac, nel menu **Titoli** della barra dei menu. Queste pagine non sono ancora state
provate su un lettore ([I menu](06-menus.md#gestire-i-menu) spiega che cosa sono e che cosa farne).

**Pagine dei capitoli come menu del disco.** Su un computer, l'elenco **Indietro porta a** offre anche
**Nessuno: le pagine sono il menu del disco** (già scelto quando il tuo menu principale è una pagina di un menu
dei capitoli). Sceglilo quando il disco non ha bisogno di un altro menu: le pagine non hanno allora **Indietro**,
la prima diventa il menu principale e non c'è nessun pulsante da mettere. Fai lo stesso con altri titoli e le
loro pagine formano un'unica serie, nell'ordine dei titoli: **Successivo**, sull'ultima pagina di un titolo,
porta alla prima pagina del titolo che segue, e **Precedente** torna indietro. Un titolo con pochi capitoli dà
una sola pagina; ha **Precedente** o **Successivo** solo quando la serie comprende altri titoli. Un menu
principale vuoto, come quello di un progetto nuovo, viene tolto; uno che contiene qualcosa resta, ma niente vi
porta più. Un titolo che ha già delle pagine dei capitoli propone invece **Aggiorna il menu dei capitoli**, che
mantiene il loro **Indietro**: elimina quelle pagine, generale di nuovo come sopra e solo dopo elimina il tuo
vecchio menu principale, di cui le nuove pagine copiano l'aspetto. Se l'impostazione **Alla fine** di un titolo, o
un pulsante di un menu conservato, portava a uno dei menu eliminati, scegli di nuovo la sua destinazione: le
verifiche di **Compila il disco** lo segnalano.

#### File di capitoli

Un video senza capitoli propri (la maggior parte dei file `.ts`, per esempio) può prendere quelli di un file
scritto da un altro programma, senza essere reincapsulato. BDStyler legge queste forme, comunque si chiami il file:

* il testo semplice di OGM, mkvmerge e mkvextract (`CHAPTER01=00:05:30.000`, poi `CHAPTER01NAME=…`);
* i capitoli XML di Matroska (MKVToolNix);
* il testo dei metadati di ffmpeg (`;FFMETADATA1`, poi `[CHAPTER]`);
* un istante per riga, `HH:MM:SS.mmm` o `M:SS`, seguito o no da un nome;
* un **numero di fotogramma** per riga, contato da 0, seguito o no da un nome: diventa un istante secondo la
  frequenza del video, che deve quindi essere costante.

I capitoli del file sostituiscono quelli del titolo, in un solo passo per **Ctrl+Z**. Un istante dopo la fine del
video viene tralasciato, come un secondo capitolo nello stesso istante; il messaggio dice quanti. Un file
inutilizzabile non cambia nulla, e il messaggio dice perché, con il numero di riga quando una riga di un elenco,
di un testo OGM o dei metadati di ffmpeg non è capita, o quando una riga dell'XML è malformata. Da riga di
comando, `bdstyler-cli new` ha l'opzione `--chapters VIDEO=FILE`.

#### Collocare i capitoli sull'immagine

Sopra l'elenco, il riquadro mostra **l'immagine del video** in un dato istante, così puoi mettere un
capitolo dove inizia una scena invece di indovinarne l'istante.

* Trascina il cursore sotto l'immagine, oppure fai clic su di esso e usa i tasti: **←** e **→** si muovono
  di un'immagine, **Maiusc + ←** e **Maiusc + →** di un secondo, **Pag su** e **Pag giù** di dieci
  secondi, **Ctrl + Pag su** e **Ctrl + Pag giù** di un minuto, **Home** e **Fine** alla prima e
  all'ultima immagine. I pulsanti **−10 s** e **+10 s** ai lati del cursore fanno lo stesso per dieci
  secondi, e **−1 s**, **‹**, **›** e **+1 s** sotto di esso per un secondo e per un'immagine.
* L'istante tra i pulsanti è quello dell'immagine mostrata, nella stessa forma dell'elenco. È sempre
  l'istante di un'immagine: a 23,976 immagini al secondo, nessuna immagine inizia a `00:00:20.000`, quindi
  andando lì si vede l'immagine di `00:00:20.020`. **Aggiungi**, con un istante digitato nel campo,
  aggiunge comunque esattamente l'istante che hai digitato.
* Un segno sul cursore indica ogni capitolo; il capitolo selezionato ne ha uno più marcato.
* **Aggiungi qui** aggiunge un capitolo all'istante mostrato, e **Sposta qui** sposta lì il capitolo
  selezionato. Ciascuno è un solo passo per **Ctrl+Z**. Valgono i soliti rifiuti: non si può aggiungere
  un capitolo dove ne inizia già un altro.
* Selezionare un capitolo nell'elenco ne mostra l'immagine, e lo stesso fa un clic sul capitolo già
  selezionato, per tornarci dopo aver guardato altrove. Anche digitare un istante nel campo sotto
  l'elenco o cambiare un istante nell'elenco lo fa.

L'immagine è quella del **tuo file video**. Quando il disco viene creato, il codificatore fa iniziare un
capitolo su un'immagine chiave alla prima immagine pari o successiva al suo istante; un cambio di
frequenza dei fotogrammi può spostare quell'immagine di una. Per un video **copiato senza ricodifica**,
ogni capitolo si sposta sull'immagine chiave più vicina del video stesso, che può essere un'immagine
diversa da quella mostrata (due capitoli che finiscono sulla stessa immagine chiave fanno sì che BDStyler
codifichi il video invece di copiarlo); una nota sotto l'immagine lo dice.

Dove non si può mostrare nessuna immagine, un messaggio ne prende il posto e dice perché: il titolo è lo
slot di un modello che aspetta ancora il suo video, il video non è stato ancora analizzato, il file non si
trova, oppure ffmpeg non ha potuto leggere un'immagine. I capitoli si possono comunque digitare come
prima.

> [!NOTE]
> Un modello il cui menu ha pulsanti dei capitoli ha bisogno di altrettanti capitoli. Quando gli dai un
> video senza capitoli, BDStyler distribuisce quel numero di capitoli in modo uniforme sul video. Non
> sostituisce mai i veri capitoli di un video.

#### Rilevare i capitoli dall'immagine e dal suono

**Rileva** cerca i punti in cui finisce una sequenza, nel video stesso, invece di tagliarlo in parti
uguali: l'immagine nera di una dissolvenza, il silenzio tra due programmi, lo stacco da una scena a
un'altra. Va bene per una registrazione televisiva, dove le pause pubblicitarie sono qualche immagine nera
e un attimo di silenzio, e per un film diviso in sequenze da dissolvenze. Si trova in **Crea
automaticamente**, sotto **Usa quelli del file**, con tre impostazioni:

* **Metodo**
  * **Fotogrammi neri**: un capitolo dove finisce un'immagine nera. Le dissolvenze tra le sequenze e,
    spesso, le pause di una registrazione.
  * **Silenzi**: un capitolo dove finisce un silenzio. Ascolta la prima traccia audio del titolo che va
    sul disco (selezionata in **Tracce audio**), quella che un lettore riproduce di default.
  * **Nero e silenzio**: un capitolo solo dove un'immagine nera e un silenzio avvengono insieme, nel
    momento in cui il primo dei due finisce. Trova il minor numero di punti, e quelli in cui una pausa è
    più probabile: una pausa in una registrazione di solito è nera e silenziosa insieme. Una pausa solo
    nera, o solo silenziosa, sfugge.
  * **Cambi di scena**: un capitolo a ogni stacco dell'immagine. Un film ne ha moltissimi, quindi è il
    metodo più rumoroso: i capitoli sono stacchi arbitrari, non sequenze, e la distanza minima fa la
    selezione.
* **Distanza minima**: da 0,5 a 240 minuti, 2 minuti all'inizio. Tra più punti più vicini di così,
  BDStyler tiene il primo. Anche l'ultimo capitolo non è mai più breve della distanza: un video di 10
  minuti con una distanza di 2 minuti non ha nessun capitolo dopo il minuto 8. Un rilevamento non fa mai
  più di 999 capitoli: oltre, BDStyler aumenta la distanza.
* **Sensibilità**: **Bassa**, **Normale** o **Alta**. Più è alta, più un'immagine nera o un silenzio può
  essere breve e contare comunque, e meno deve essere scuro o silenzioso. **Normale** è l'impostazione con
  cui BDStyler è stato verificato.

Fai clic su **Rileva**. Una finestra mostra l'avanzamento mentre BDStyler legge tutto il video, e
**Annulla** lo ferma: non cambia nulla. Ci vuole tempo. Per due ore di video 1080p, aspettati da 6 a 7
minuti circa, un'estrapolazione da una misura su due minuti di H.264 su quattro core del processore; un
computer più lento, un video 4K o HEVC richiedono di più. Una ricerca dei soli silenzi legge soltanto il
suono, ed è molto più rapida.

Quando finisce, il nuovo elenco **sostituisce** il vecchio in un solo passo. Il primo capitolo è a
`00:00:00.000`, e i capitoli si chiamano «Capitolo 1», «Capitolo 2»… Un capitolo va dove l'immagine nera o
il silenzio **finisce**, perché la sequenza inizia quando si ferma. Il messaggio sotto la tabella dà il
numero, per esempio «3 capitoli rilevati.» (compreso il primo). **Ctrl+Z** riporta l'elenco precedente,
con i nomi che avevi digitato, che il nuovo elenco non conserva. Poi lavora su di esso come su qualsiasi
elenco: **Sposta qui** mette un capitolo sull'immagine giusta, **Elimina** ne toglie uno, e i nomi si
possono cambiare.

* Se un pulsante di un menu porta a un capitolo che il nuovo elenco non ha, il messaggio aggiunge «alcuni
  pulsanti portano al capitolo 12, il video ne ha solo 3». Le verifiche bloccano allora la compilazione
  finché il titolo non ha abbastanza capitoli o il pulsante non porta altrove.
* Se non si trova nulla, il messaggio dice «Nessuna interruzione trovata: i capitoli non sono cambiati.
  Prova un altro metodo, una sensibilità più alta o una distanza più breve.»
* **Rileva** richiede un video analizzato e ancora dove il progetto dice che si trova. Altrimenti il
  pulsante è disattivato e il suo suggerimento dice perché (uno slot che aspetta ancora il suo video, un
  video non analizzato, un file senza video); se il file nel frattempo è sparito, il messaggio sotto la
  tabella lo dice quando fai clic.
* **Silenzi** e **Nero e silenzio** richiedono una traccia audio nel file.
* Un video che **cambia a metà**, nella dimensione dell'immagine o nella disposizione del suono (due
  registrazioni unite, un film in 5.1 e le sue pubblicità in stereo), viene letto fino alla fine: ciò che
  si trova prima e dopo il cambio viene conservato, e un'immagine nera o un silenzio che lo attraversa
  conta una volta sola (come due che distano meno di un secondo). Sfuggono due cose: uno stacco
  dell'immagine proprio nell'istante in cui cambia la dimensione, e un'immagine nera o un silenzio che il
  cambio taglia in due parti entrambe più brevi della durata minima della sensibilità ([guida
  avanzata](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle)).
* Esegue ffmpeg, quindi ffmpeg deve essere installato ([Installare
  ffmpeg](02-installing.md#installare-ffmpeg)). Una versione di ffmpeg che non ha il filtro di un metodo
  dice quale nel messaggio (“Questo «ffmpeg» non può eseguire questo rilevamento: manca il filtro
  «scdet».”).
* Un errore viene mostrato in rosso sotto la tabella. Quando cita il lungo percorso di un file, il
  messaggio va a capo dentro la scheda, e puntandolo si vede tutto il testo.

Le impostazioni sono state verificate su video di prova fatti apposta, non su una raccolta di registrazioni
reali. Un'immagine nera o un silenzio di una frazione di secondo sfugge a **Normale** e può richiedere
**Alta**; una registrazione con bande nere attorno all'immagine, o con rumore, può richiedere un altro
livello. **Bassa** e **Alta** sono punti di partenza. L'immagine sopra l'elenco mostra ogni capitolo,
quindi guardali prima di andare avanti. La [guida
avanzata](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound) dà i
valori che stanno dietro a ciascun livello.

Per un video **copiato senza ricodifica**, ogni capitolo si sposta sull'immagine chiave più vicina, come
per i capitoli digitati. I capitoli rilevati distano almeno 30 secondi (la più piccola **Distanza
minima**) e un video che si può copiare ha un'immagine chiave almeno ogni secondo, quindi in pratica non
finiscono sulla stessa. I capitoli che digiti, o che aggiungi con **Aggiungi qui**, possono essere più
vicini di così: se due di essi finiscono sulla stessa immagine chiave, BDStyler codifica il video invece
di copiarlo.

### Tracce audio

Un video può contenere più tracce audio: lingue, un commento, un'audiodescrizione. La tabella le elenca
tutte:

* **La casella** all'inizio di una riga: deselezionala per lasciare la traccia fuori dal disco. Ne resta
  sempre almeno una.
* **Traccia** e **Lingua**: la lingua è un codice di tre lettere: `ita` (italiano), `eng` (inglese),
  `fre` (francese), `ger` (tedesco), `spa` (spagnolo), `und` (non determinata)… I lettori lo mostrano nel
  loro menu audio. Correggilo se il file dice `und`.
* **Disco**: il numero che la traccia avrà sul disco e che cosa diventa: **copiata** così com'è (una
  traccia Dolby Digital che segue le regole), oppure **codificata** in Dolby Digital (AC-3), in 5.1 o in
  stereo.
* Le frecce spostano una traccia su o giù: la prima traccia è quella che il lettore riproduce per
  impostazione predefinita, e i numeri sono quelli usati dai pulsanti «Scegli la traccia audio 2». Un
  pulsante può anche scegliere un audio in base alla sua [lingua](07-buttons.md#scegliere-per-lingua): ogni
  titolo riproduce allora la sua prima traccia in quella lingua.
* **Audio della traccia selezionata**, sotto la tabella: che cosa fa il disco dell'audio della traccia che
  hai selezionato (vedi sotto).

Un video senza audio riceve una traccia muta: ogni titolo Blu-ray deve averne una. Un disco contiene al
massimo 32 tracce audio per titolo: le tracce selezionate oltre la trentaduesima vengono escluse.

#### L'audio di una traccia: convertito, oppure l'originale

Per impostazione predefinita BDStyler fa ciò che ha sempre fatto: una traccia Dolby Digital (AC-3) che
segue le regole viene copiata così com'è, e ogni altro audio (DTS, TrueHD, FLAC, AAC…) viene **convertito
in AC-3**, in 5.1 da sei canali in su e in stereo sotto. L'impostazione **Bitrate AC-3** della
[finestra Compila il disco](09-making-the-disc.md#codifica) fissa quanto spazio occupa quella
conversione. Non cambia nulla su un disco che hai già fatto.

L'elenco **Audio della traccia selezionata** ha due voci:

* **Convertito in AC-3 se serve** (il valore predefinito): ciò che è descritto sopra.
* **Audio originale (sperimentale)**: BDStyler mantiene l'audio com'è nel file, quando il formato Blu-ray
  lo permette:
  * una traccia **DTS** (DTS, DTS-ES, DTS-HD High Resolution, DTS-HD Master Audio) viene **copiata** così
    com'è;
  * una traccia **TrueHD** (Dolby Atmos compreso) viene **copiata** così com'è, con un **core AC-3** che
    BDStyler ricava da essa e le aggiunge: i lettori e gli amplificatori che non leggono il TrueHD
    riproducono quel core;
  * un'altra traccia **senza perdita** (FLAC, ALAC, PCM) viene scritta come **LPCM**, l'audio non compresso
    del Blu-ray, con i canali, la frequenza di campionamento e la profondità (16 o 24 bit) del file;
  * una traccia Dolby Digital resta copiata, come per impostazione predefinita.

  Un audio che il formato Blu-ray non può portare così com'è (mono, 44,1 kHz, E-AC-3, AAC, una traccia
  LPCM 7.1 a 24 bit, una traccia DTS Express o DTS 96/24…) viene comunque convertito in AC-3. Il motivo è
  scritto in arancione sotto l'elenco, e nel suggerimento della cella **Disco** della traccia. Per un
  [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale) (AVCHD, dalla 2.6.0), anche una
  traccia DTS viene convertita in AC-3, e una traccia senza perdita viene scritta come LPCM a 48 kHz al
  massimo.

**Questa scelta è sperimentale.** Un solo lettore Blu-ray ha riprodotto un disco fatto con essa (un
Panasonic DP-UB150, con una traccia DTS 5.1 e una LPCM 5.1, con l'audio inviato a un televisore), e
il DTS-HD Master Audio non si è potuto nemmeno provare dove viene costruito BDStyler; la copia del TrueHD
non è stata provata su nessun lettore. Fai prima un **disco riscrivibile** o una cartella, e riproducilo sul tuo lettore prima di masterizzare un disco che
vuoi conservare. Tre cose da sapere:

* **Queste tracce occupano molto spazio.** Una traccia DTS occupa 1,5 Mbit/s, una traccia LPCM 5.1 a 24
  bit e 48 kHz circa 7 Mbit/s, una traccia DTS-HD Master Audio fino a 24,5 Mbit/s, e una traccia TrueHD, con
  il suo core, fino a circa 20,5 Mbit/s. Ciò che occupa l'audio, l'immagine non lo ha: il film viene codificato
  a un bitrate più basso, e BDStyler ti avvisa quando l'immagine scende sotto la soglia per un buon risultato. Lo
  spazio di una traccia DTS-HD Master Audio o TrueHD è stimato per eccesso, quindi l'indicatore delle dimensioni
  può dire **non entra** per un disco che entrerebbe.
* **Un audio copiato non viene completato con il silenzio.** Un audio codificato viene tagliato o
  completato alla lunghezza del film; una copia non viene toccata. Se l'audio è più corto dell'immagine, si
  interrompe prima della fine.
* La colonna **Disco** lo dice in poche parole, perché il riquadro è stretto: *1 · DTS-HD MA* per una
  copia DTS, *3 · LPCM 5.1* per un audio senza perdita scritto come LPCM. Ciò che la cella omette (la
  disposizione di una traccia DTS, la profondità e la frequenza di una traccia LPCM) è nel suo
  **suggerimento**: punta la cella.

La scelta si fa traccia per traccia, e **Annulla** la riporta indietro come ogni altra modifica. Viene
ricordata nel progetto, e **Analizza di nuovo** la mantiene finché le tracce del titolo sono ancora nel
file.

#### Il volume del disco

Dalla 1.3.0, la [finestra Compila il disco](09-making-the-disc.md#codifica) ha una casella, **Normalizza
il volume (EBU R128, -23 LUFS)**, disattivata per impostazione predefinita. Selezionata, ogni audio che
BDStyler **codifica** (le tracce convertite dei tuoi film e la musica dei menu) viene portato allo stesso
livello, -23 LUFS, il livello che EBU R128 raccomanda per un programma. **LUFS** è un'unità di sonorità:
quanto forte sembra un audio, cosa che un misuratore di picchi non dice. Che cosa fa la casella alla
tabella delle tracce:

* Una traccia che viene **convertita** in AC-3 è normalizzata come la musica dei menu: per essa nella
  tabella non cambia nulla.
* Una traccia Dolby Digital (AC-3) che segue le regole verrebbe **copiata** così com'è, e una copia non si
  può regolare: con la casella selezionata viene **codificata di nuovo**, e la sua cella **Disco** dice
  l'audio che diventa («AC-3 5.1») dove prima diceva «copiata». Il suggerimento della cella dice perché, e
  le verifiche nominano la traccia, il bitrate a cui viene codificata e la piccola perdita di qualità.
* Un audio che viene **mantenuto com'è** (l'audio originale di una traccia, sperimentale: una traccia DTS o TrueHD,
  o una senza perdita scritta come LPCM; una traccia Dolby Digital che hai scelto di mantenere) non viene
  **mai toccato**: resta al livello del suo file, quindi il disco non è uniforme per esso. Lo dicono il
  suggerimento della sua cella e le verifiche.

Ciò che BDStyler può sapere solo dopo aver misurato un audio (troppo basso o con picchi troppo netti per
raggiungere il livello, oppure silenzioso e impossibile da misurare) viene detto **durante la
compilazione**, tra gli avvisi del suo registro, non nelle verifiche che la precedono; un audio che non si
può misurare non riceve nessun guadagno, e una traccia AC-3 che la casella codifica di nuovo resta
codificata di nuovo.

Il livello è stato verificato con una misura software, entro circa 1 LU, e **non è ancora stato provato su
un lettore**. [Dettagli](../../advanced-guide/02-video-and-audio.md#loudness-normalization).

### Sottotitoli

La tabella elenca i sottotitoli che il video contiene e i file di sottotitoli che aggiungi.

* **Aggiungi…** aggiunge dei file di sottotitoli: file SRT, ASS, SSA (SubStation Alpha) e WebVTT,
  riconosciuti dalla fine del nome (`.srt`, `.ass`, `.ssa`, `.vtt`, anche in maiuscolo). La loro lingua
  viene dedotta dal nome: `film.it.srt` è in italiano, `film.en.vtt` in inglese. Controllala nella colonna
  **Lingua**. Da un file ASS o SSA BDStyler mantiene il testo, il corsivo, il grassetto e la sottolineatura,
  e se una riga sta in alto, al centro o in basso; i colori, i caratteri e le posizioni del file non
  vengono disegnati, e la compilazione lo dice, a meno che tu non selezioni **Mantieni gli stili
  (sperimentale)** per la traccia (vedi sotto). I livelli del file non vengono disegnati, tranne in un
  caso: una riga che una riga di un livello superiore ripete (stesso testo e stessi tempi, la copia che dà
  un'ombra al testo) viene mostrata una sola volta. Anche un file WebVTT mantiene il suo testo, il corsivo,
  il grassetto e la sottolineatura, e ogni riga sta in basso: le sue impostazioni `line`, `position` e
  `align` non vengono lette.
* **Rimuovi** rimuove il file di sottotitoli selezionato (le tracce proprie del video vengono invece
  deselezionate).
* Le caselle, **Lingua**, **Disco** e le frecce funzionano come per le tracce audio. Un disco
  contiene al massimo 32 tracce di sottotitoli per titolo.
* **All'avvio**: una traccia che viene mostrata dall'inizio del titolo, per esempio i sottotitoli in
  italiano di un film in inglese. Senza di essa, il titolo inizia senza sottotitoli, e lo spettatore li
  attiva con il telecomando o con un pulsante di menu.

BDStyler disegna il testo dei sottotitoli come immagini, la forma di cui hanno bisogno i lettori Blu-ray.
La loro dimensione (piccoli, normali o grandi) e il loro colore (bianchi o gialli) si scelgono per tutto
il disco nella finestra **Compila il disco**, insieme al loro contorno, al loro margine, a un riquadro
dietro di essi (sperimentale) e al loro carattere. Il corsivo e il grassetto vengono mantenuti, e una riga
può stare nella parte alta dell'immagine.

Una traccia può anche avere un **aspetto proprio** (dalla 1.5.0): selezionala nella tabella, e sotto la
tabella **Impostazioni della traccia selezionata** ha due elenchi, **Colore** e **Dimensione**, la cui
prima voce, **Come il disco**, è ciò che ogni traccia ha finché non le viene data un'altra voce. Ogni scelta è
un passo per **Ctrl+Z**, e la colonna **Disco** lo dice sotto il numero della traccia (*2 · renderizzata
/ gialla, grande*). Serve per un film con, per esempio, sottotitoli gialli per una lingua e bianchi per
un'altra. Solo una traccia che BDStyler disegna da un testo (un file di sottotitoli, una traccia di testo
del video) può averlo: una traccia PGS copiata da un video Blu-ray, e una traccia a immagini convertita da
un DVD o da una registrazione televisiva (vedi sotto), mantengono le immagini che hanno, e l'elenco lo
dice. Il contorno, il margine, il riquadro e il carattere restano quelli del disco. Come il resto
dell'aspetto, non è ancora stato provato su un lettore.

Una traccia che non è in sincronia con l'immagine si può spostare nel tempo (dalla 1.5.0): sotto la stessa
intestazione, **Sfasamento** sposta tutta la traccia, in millisecondi. Un numero positivo ritarda i sottotitoli,
uno negativo li anticipa; le frecce lo spostano di 100 ms e si può scrivere qualsiasi numero intero, fino a
un'ora in un senso o nell'altro. Vale per ogni traccia che va sul disco, anche per una traccia PGS copiata
dal video (le sue schermate vengono spostate, le sue immagini non vengono toccate). Ciò che lo sfasamento
spinge prima dell'inizio del video o dopo la sua fine non viene masterizzato, e la compilazione dice
quante schermate sono: un sottotitolo di testo che è solo in parte prima dell'inizio comincia all'inizio,
mentre una schermata PGS copiata che comincerebbe prima viene scartata per intero. Una schermata che lo
sfasamento lascia con meno di 0,2 s dentro il video non viene mostrata, come per ogni sottotitolo. La
colonna **Disco** non lo dice (il suo suggerimento sì). Ogni modifica è un passo per **Ctrl+Z**, e le
modifiche consecutive della stessa traccia ne fanno uno solo. Lo sfasamento non è ancora stato provato su
un lettore.

**Traccia forzata (sperimentale, dalla 1.5.0).** Sotto lo sfasamento, la casella **Traccia forzata
(sperimentale)** contrassegna ogni sottotitolo della traccia come sottotitolo *forzato*, di quelli che
vanno mostrati anche quando lo spettatore ha disattivato i sottotitoli, come le battute in una lingua
straniera in un film. BDStyler la seleziona per te quando una traccia di testo o a immagini (DVD,
registrazione televisiva) del video è contrassegnata come forzata, e quando si aggiunge un file di
sottotitoli il cui nome ha la parola **forced** dopo il titolo (`film.forced.it.srt`, `film.it.forced.srt`,
`film.forced.pt-BR.srt`: `The.Forced.Hand.it.srt` non è forzato, *Forced* fa parte del suo titolo). Non è
offerta per una traccia PGS copiata da un video Blu-ray, che mantiene gli indicatori che ha; la scheda lo dice,
e lo dice anche la compilazione. Ogni modifica è un passo per **Ctrl+Z**. **Nessun lettore è stato provato
con essa, e BDStyler non sa se uno mostra una traccia forzata a sottotitoli disattivati**: dipende dalla
traccia di sottotitoli che il lettore tiene selezionata, cosa che BDStyler non sceglie, e solo una traccia
scelta in **All'avvio** viene mostrata di sicuro ([Compatibility and
limits](../../advanced-guide/10-compatibility-and-limits.md), in inglese).

**Mantenere gli stili di una traccia ASS o SSA (sperimentale, dalla 1.5.0).** Sotto la casella forzata,
**Mantieni gli stili (sperimentale)** serve per una traccia di un file ASS o SSA, o di una traccia ASS o
SSA del video: viene disegnata **con i colori e nei punti che il suo script indica** invece dell'aspetto
del disco. Vengono mantenuti: il colore di ogni stile e di ogni tag di colore del testo (più colori in una
riga funzionano), l'allineamento, i margini e i punti `\pos`, riportati dalla dimensione dell'immagine
dello script a quella del disco (1920 × 1080 o 1280 × 720); un testo non è mai più vicino a un bordo di
quanto lo siano i margini del disco (l'area sicura dei titoli e, con un riquadro, il suo spessore interno).
Le lettere sono opache, il contorno resta nero (quindi lettere nere o molto scure si perdono in esso), e
l'elenco **Colore** è disattivato per la traccia, con una frase che dice perché (l'elenco **Dimensione**
conta ancora). Non vengono mantenuti: la trasparenza, i colori del contorno e dell'ombra, i caratteri e le
dimensioni, gli spostamenti, le dissolvenze, il karaoke, i disegni, la rotazione e la scala. Una riga in
alto e una in basso mostrate insieme vengono disegnate come un'unica immagine; le righe di uno stesso
allineamento che lo script mette davvero distanti vengono disegnate una sopra l'altra se si incontrano (un
lettore di ASS le sposterebbe). La compilazione dice che cosa viene mantenuto e che cosa no, una volta per
ogni film; una traccia che non è ASS o SSA non ha niente da mantenere (la casella è disattivata). Ogni
modifica è un passo per **Ctrl+Z**. **Nessun lettore è stato provato con essa** (le immagini usano una
tavolozza propria per ogni schermata, fino a 254 colori), e una traccia che non lo chiede viene scritta
come prima ([Guida avanzata, Subtitles](../../advanced-guide/03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental), in inglese).

**Sottotitoli a immagini di DVD e registrazioni televisive (sperimentale, dalla 1.5.0).** Un video che
viene da un DVD (i suoi sottotitoli sono immagini, i *VobSub* dei file Matroska e dei file DVD) o da una
registrazione televisiva (i sottotitoli *DVB*) ha tracce che BDStyler **converte nel formato Blu-ray**
quando compila il disco: si selezionano come le altre, e la colonna **Disco** dice *3 · convertita*.
Le immagini vengono scalate sull'immagine del video, così restano dove erano, e mantengono i colori che
hanno. È **sperimentale**: nessun lettore ha riprodotto una traccia così (immagini ingrandite da 480 o 576
righe, con più colori ciascuna, sono più grandi delle immagini di un testo), e la conversione di BDStyler è
stata provata su flussi fatti dai codificatori di ffmpeg, **non su DVD o registrazioni reali**, che possono
differire (sottoimmagini forzate, più regioni, sottoimmagini senza fine). La compilazione rilegge il video
una volta in più per esse, il che richiede più tempo su un file grande.
[Dettagli](../../advanced-guide/03-subtitles.md#picture-subtitles-dvd-dvb) (in inglese).

Alcuni sottotitoli non possono andare sul disco: i sottotitoli XSUB dei file DivX, qualsiasi altro formato
a immagini, un file che non è un file di sottotitoli (SRT, ASS, SSA o WebVTT) e i sottotitoli Blu-ray fatti
per un'altra dimensione d'immagine. La tabella li segna come **ignorata**, e il suo suggerimento dice
perché.

## Buono a sapersi

* **Dimensione dell'immagine**: ogni titolo è in Full HD, 1920 × 1080, a meno che tu non scelga un disco
  **720p** con **Formato video** nella finestra **Compila il disco** (1280 × 720, vedi sotto). Un video
  più piccolo viene ingrandito, uno più grande (4K) viene ridotto, e un video che non ha la forma 16:9
  riceve delle bande nere, senza essere deformato.
* **Fotogrammi al secondo**: un disco di BDStyler ha una sola frequenza per tutti i suoi titoli, 23,976
  fotogrammi al secondo (la cadenza del cinema), a meno che tu non scelga 25 o 29,97 con **Fotogrammi**
  nella finestra **Compila il disco** ([Creare il disco](09-making-the-disc.md#codifica)), che propone
  anche la frequenza che si adatta ai tuoi video. Un'eccezione: un video 1080p a 50 o 59,94 la cui copia è
  forzata su un Blu-ray, fuori dallo standard, conserva la sua frequenza (vedi [Riproduzione](#riproduzione)). Su un
  disco **720p** le frequenze sono invece 23,976, 50
  e 59,94 (vedi sotto). I video registrati a un'altra frequenza (la maggior parte dei telefoni e delle
  videocamere gira a 25, 30, 50 o 60 fotogrammi al secondo) vengono convertiti: alcuni fotogrammi vengono
  ripetuti o saltati, il che può rendere certi movimenti un po' a scatti. La velocità non cambia, e
  l'audio, i capitoli e i sottotitoli restano al loro posto. Le verifiche della finestra lo dicono per
  ogni titolo, con ciò che si perde (per esempio «immagini scartate al ritmo di 1 al secondo (una su 24)»
  per un video a 25 fotogrammi al secondo su un disco a 23,976), e lo dice anche il rapporto del titolo
  (**Fotogrammi: …**, subito sotto la riga del video). Un video esattamente al doppio della frequenza del
  disco (50 su un disco a 25, 60 su uno a 29,97) perde semplicemente un fotogramma su due, in modo
  regolare (se la sua analisi è stata fatta da una versione precedente alla 1.3.0, le verifiche dicono
  invece che la scelta è lasciata al convertitore e può essere irregolare, e chiedono di usare **Analizza
  di nuovo**). La
  [guida avanzata](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) (in inglese) ne
  dà i dettagli.
* **Dischi 720p (sperimentali)**: **Formato video** nella finestra **Compila il disco**
  ([Creare il disco](09-making-the-disc.md#codifica)) può rendere il disco 1280 × 720, progressivo, a
  23,976, 50 o 59,94 immagini al secondo. **Un solo lettore ha riprodotto in parte un disco così, solo a 50 immagini al
  secondo** (il disco è partito e il film è stato riprodotto con i suoi sottotitoli, nient'altro è stato
  verificato); 23,976 e 59,94 **non sono ancora stati provati su un lettore**: lascia
  1080 per un disco da cui dipendi. I tuoi video vengono scalati a 1280 × 720, e un video a 25 o 29,97
  passa a 50 o 59,94 con ogni immagine mostrata due volte, così che nulla viene scartato. Su un disco così
  non c'è il 1080i nativo, e un video si può copiare senza ricodifica solo se è già 1280 × 720,
  progressivo, alla frequenza del disco ([Copia senza ricodificare](#riproduzione), anch'essa
  sperimentale).
  Scegliere il formato converte anche i **menu** (vedi [I menu](06-menus.md)). La
  [guida avanzata](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (in inglese) ne dà i
  dettagli.
* **Video interlacciati** (vecchie videocamere, registrazioni televisive): vengono deinterlacciati mentre
  vengono convertiti, quando l'analisi li riconosce; la scelta **Deinterlacciamento** del titolo
  ([sopra](#riproduzione)) può disattivarlo o forzarlo. Un progetto fatto prima di BDStyler 1.3.0 che
  contiene un video così esce ora diverso (senza le righe a pettine): scegli **Non deinterlacciare** per
  riavere la vecchia immagine. La
  [guida avanzata](../../advanced-guide/02-video-and-audio.md#interlaced-videos) (in inglese) ne dà i
  dettagli.
* **Qualità**: la conversione conserva al meglio la qualità del video; non può aggiungerne.

Avanti: [I menu](06-menus.md).
