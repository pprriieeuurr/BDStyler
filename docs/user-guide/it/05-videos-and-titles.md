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
* **Rileva** cerca nel video stesso i fotogrammi neri, i silenzi o i cambi di scena e sostituisce tutti i
  capitoli con quelli che trova
  ([qui sotto](#rilevare-i-capitoli-dallimmagine-e-dal-suono)).

Due capitoli non possono iniziare nello stesso istante, né dopo la fine del video: BDStyler rifiuta e
dice perché. Fai iniziare il primo capitolo a `00:00:00.000`, all'inizio del video, come si aspettano i
lettori.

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
e un attimo di silenzio, e per un film diviso in sequenze da dissolvenze. Si trova sotto **Usa quelli del
file**, con tre impostazioni:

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
  messaggio va a capo dentro il riquadro, e puntandolo si vede tutto il testo.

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
