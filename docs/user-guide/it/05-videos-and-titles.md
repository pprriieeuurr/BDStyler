# 5. Video e titoli

Ogni video del disco è un **titolo**. Questo capitolo mostra come aggiungerli e come regolare ciò che lo
spettatore troverà in ciascuno: capitoli, tracce audio e sottotitoli.

## Aggiungere video

* **Home › Aggiungi video** (anche nelle schede **Inserisci** e **Titoli**), poi scegli uno o più file.
* Oppure trascina i file dal tuo gestore di file e rilasciali nella finestra.

BDStyler accetta i file video comuni: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`, `.m4v`,
`.wmv`, e qualsiasi altro file che ffmpeg legga (scegli **Tutti i file** nella finestra di apertura).

Se il progetto viene da un modello, i video riempiono prima i suoi **slot** (i titoli che aspettano un
video), nell'ordine naturale dei loro nomi di file: `Episodio 2` viene prima di `Episodio 10`. Dai ai tuoi
file dei nomi nell'ordine che vuoi, oppure riempi gli slot uno per uno. I video in più diventano nuovi
titoli, in fondo all'elenco.

### Assegnare o sostituire un video

* Fai doppio clic su uno slot nel riquadro di sinistra, oppure seleziona un titolo e fai clic su
  **Titoli › Scegli il video**.
* Su un titolo che ha già un video, lo stesso comando lo sostituisce. Il titolo conserva il nome, ciò che
  viene dopo e i pulsanti che portano a esso.

### Rimuovere ciò che non serve

* **Titoli › Rimuovi gli slot vuoti** rimuove ogni titolo che non ha ancora un video, e i pulsanti che
  portavano a esso. Ciò che veniva dopo viene ricollegato: in una serie di sei episodi di cui ne hai
  riempiti quattro, l'episodio 4 torna allora al menu invece di passare a un episodio 5 vuoto.
* **Titoli › Elimina** elimina il titolo selezionato. I pulsanti che portavano a esso restano senza
  destinazione: la loro azione si legge **Riproduci un titolo (non trovato)** nel riquadro **Proprietà**,
  e sul disco non farebbero nulla. Dai loro un'altra azione, oppure eliminali anche loro.

## L'analisi di un video

Quando si aggiunge un video, BDStyler lo legge con ffprobe: durata, immagine, tracce audio, sottotitoli e
capitoli. Il titolo mostra allora uno di questi simboli nel riquadro di sinistra:

* **○ video da scegliere**: uno slot di un modello, ancora senza video.
* **✓ conforme**: l'immagine e il suono seguono già le regole del Blu-ray.
* **↻ da convertire**: il video verrà convertito durante la creazione del disco. È normale per quasi tutti
  i video: i telefoni, le videocamere e internet usano formati diversi dal Blu-ray.
* **✗ nessuna traccia video**: il file non contiene immagini, per esempio un file audio.
* **? non analizzato**: ffprobe non è riuscito a leggere il file, oppure ffmpeg non viene trovato. Il
  titolo viene aggiunto comunque, e la barra di stato dice che cosa non ha funzionato.

Passa il mouse sul titolo per leggere il dettaglio, oppure usa **Titoli › Rapporto di analisi** per il
rapporto completo di ogni traccia. **Titoli › Analizza di nuovo** rilegge il file, dopo averlo sostituito
o dopo aver sistemato ffmpeg.

## Il riquadro Titolo

Seleziona un titolo nel riquadro di sinistra: il riquadro di destra mostra tutto ciò che lo riguarda. Ogni
modifica si annulla con **Ctrl+Z**.

![Il riquadro Titolo: il nome, il file e la sua analisi, che cosa succede alla fine, i capitoli e le tracce audio e di sottotitoli](../../images/title-panel.png)

### Nome, file e analisi

* **Nome**: il nome del titolo in BDStyler (nel riquadro di sinistra, nelle azioni dei pulsanti). Lo
  spettatore non lo vede mai: ciò che compare sullo schermo è il testo dei pulsanti.
* **File**: il video, con **Scegli il video…** (o **Sostituisci il video…**).
* **Analisi**: il risultato dell'analisi, con **Analizza di nuovo** e **Rapporto…**.

### Riproduci

* **Alla fine**: che cosa fa il lettore quando il titolo finisce:
  * **Torna al menu principale** (la scelta abituale);
  * **Menu «…»**: un altro menu, come quello dei capitoli o degli extra;
  * **Riproduci «…»**: un altro titolo, per concatenare gli episodi o i momenti di un matrimonio;
  * **Interrompi la riproduzione**.
* **Video**: come viene trattata l'immagine.
  * **Automatico (converti se necessario)**: il video viene convertito nel formato Blu-ray. Lascia questa
    opzione.
  * **Ricodifica sempre**: oggi è uguale ad **Automatico**: l'immagine viene sempre convertita.
  * **Copia senza ricodificare (sperimentale)**: un video che è già nel formato Blu-ray (H.264,
    1920 × 1080, 23,976 fotogrammi al secondo) viene copiato così com'è, senza alcuna perdita e molto più
    in fretta. BDStyler lo verifica fotogramma per fotogramma; se non va bene, viene convertito comunque,
    con un avviso. Finora un video copiato è stato riprodotto da un solo lettore da salotto: prova
    un disco così sul tuo.

### Capitoli

L'elenco dei capitoli, ciascuno con il suo istante di inizio e un nome facoltativo. Gli istanti si
scrivono `ore:minuti:secondi.millisecondi`, come `00:05:30.000` per cinque minuti e mezzo.

* Fai clic su un istante o su un nome per modificarlo.
* Digita un istante nel campo sotto l'elenco e fai clic su **Aggiungi**; con il campo vuoto, **Aggiungi**
  mette un capitolo dopo l'ultimo.
* **Elimina** elimina il capitolo selezionato.
* **Crea capitoli** sostituisce tutti i capitoli con uno ogni N minuti (scegli N in **Ogni**).
* **Usa quelli del file** riprende i capitoli che il file video contiene, se ne ha.

Due capitoli non possono iniziare nello stesso istante, né dopo la fine del video: BDStyler rifiuta e
dice perché. Fai iniziare il primo capitolo a `00:00:00.000`, all'inizio del video, come si aspettano i
lettori.

> [!NOTE]
> Un modello il cui menu ha pulsanti dei capitoli ha bisogno di altrettanti capitoli. Quando gli dai un
> video senza capitoli, BDStyler distribuisce quel numero di capitoli in modo uniforme sul video. Non
> sostituisce mai i veri capitoli di un video.

### Tracce audio

Un video può contenere più tracce audio: lingue, un commento, un'audiodescrizione. La tabella le elenca
tutte:

* **Masterizzata**: deseleziona una traccia per lasciarla fuori dal disco. Ne resta sempre almeno una.
* **Traccia** e **Lingua**: la lingua è un codice di tre lettere: `ita` (italiano), `eng` (inglese),
  `fre` (francese), `ger` (tedesco), `spa` (spagnolo), `und` (non determinata)… I lettori lo mostrano nel
  loro menu audio. Correggilo se il file dice `und`.
* **Sul disco**: il numero che la traccia avrà sul disco e che cosa diventa: **copiata** così com'è (una
  traccia Dolby Digital che segue le regole), oppure **codificata** in Dolby Digital (AC-3), in 5.1 o in
  stereo.
* Le frecce spostano una traccia su o giù: la prima traccia è quella che il lettore riproduce per
  impostazione predefinita, e i numeri sono quelli usati dai pulsanti «Scegli la traccia audio 2».

Un video senza audio riceve una traccia muta: ogni titolo Blu-ray deve averne una.

### Sottotitoli

La tabella elenca i sottotitoli che il video contiene e i file di sottotitoli che aggiungi.

* **Aggiungi SRT…** aggiunge un file di sottotitoli in formato SRT, il più comune. La sua lingua viene
  dedotta dal nome: `film.it.srt` è in italiano, `film.en.srt` in inglese. Controllala nella colonna
  **Lingua**.
* **Rimuovi** rimuove il file SRT selezionato (le tracce proprie del video vengono invece deselezionate).
* **Masterizzata**, **Lingua**, **Sul disco** e le frecce funzionano come per le tracce audio. Un disco
  contiene al massimo 32 tracce di sottotitoli per titolo.
* **All'avvio**: una traccia che viene mostrata dall'inizio del titolo, per esempio i sottotitoli in
  italiano di un film in inglese. Senza di essa, il titolo inizia senza sottotitoli, e lo spettatore li
  attiva con il telecomando o con un pulsante di menu.

BDStyler disegna il testo dei sottotitoli come immagini, la forma di cui hanno bisogno i lettori Blu-ray.
La loro dimensione (piccoli, normali o grandi) e il loro colore (bianchi o gialli) si scelgono per tutto
il disco nella finestra **Compila il disco**. Il corsivo e il grassetto vengono mantenuti, e una riga può
stare nella parte alta dell'immagine.

Alcuni sottotitoli non possono ancora andare sul disco: i sottotitoli in immagini dei DVD o delle
registrazioni televisive, e i sottotitoli Blu-ray fatti per un'altra dimensione d'immagine. La tabella li
segna come **Non masterizzata**.

## Buono a sapersi

* **Dimensione dell'immagine**: ogni titolo è in Full HD, 1920 × 1080. Un video più piccolo viene
  ingrandito, uno più grande (4K) viene ridotto, e un video che non ha la forma 16:9 riceve delle bande
  nere, senza essere deformato.
* **Fotogrammi al secondo**: un disco di BDStyler viene riprodotto a 23,976 fotogrammi al secondo, la
  cadenza del cinema. I video registrati a 25, 30, 50 o 60 fotogrammi al secondo (la maggior parte dei
  telefoni e delle videocamere) vengono convertiti: alcuni fotogrammi vengono ripetuti o saltati, il che
  può rendere certi movimenti un po' a scatti. Le verifiche della finestra **Compila il disco** lo
  segnalano per ogni titolo. La
  [guida avanzata](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) (in inglese)
  spiega come fare un disco a 25 o 29,97 fotogrammi al secondo.
* **Video interlacciati** (vecchie videocamere, registrazioni televisive): vengono convertiti senza
  togliere l'interlacciamento: sottili righe orizzontali possono comparire nei movimenti. Deinterlacciali
  prima in un programma di montaggio.
* **Qualità**: la conversione conserva al meglio la qualità del video; non può aggiungerne.

Avanti: [I menu](06-menus.md).
