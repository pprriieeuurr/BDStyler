# 3. Il tuo primo disco, passo dopo passo

Questo capitolo crea un disco completo in una volta sola: un film con un menu principale e un menu di sei
capitoli, a partire dal modello **Film**. Conta qualche minuto di lavoro, più il tempo che BDStyler
impiega per convertire il video (all'incirca la durata del video, spesso di più) e per masterizzare il
disco (pochi minuti per un disco piccolo, un'ora o più per un disco pieno). I capitoli successivi
descrivono ogni passaggio in dettaglio.

## Prima di iniziare

* [Installa BDStyler e ffmpeg](02-installing.md), e verifica ffmpeg in **File › Preferenze**.
* Metti il tuo video in una cartella a sé, per esempio `Documenti\Il nostro film\film.mp4`. Anche il
  progetto verrà salvato lì: un progetto salvato accanto ai suoi video si può spostare o copiare insieme
  a loro, su un altro disco o su un altro computer.

## 1. Parti da un modello

Avvia BDStyler. La sua [vista File](04-the-window.md#la-vista-file) si apre sulla pagina **Home**, che
mostra i primi modelli e i tuoi progetti recenti.

![La pagina Nuovo della vista File: il progetto vuoto e i quindici modelli, uno dei quali selezionato con le sue tre combinazioni di colori](../../images/it/start-page.webp)

* Fai clic su **Film** nella pagina **Home**: il progetto viene creato subito, con i colori abituali del
  modello.
* Oppure fai clic su **Tutti i modelli** per aprire la pagina **Nuovo**: mostra ogni modello con ciò che
  contiene e le sue **combinazioni di colori** (tre per modello). Scegline una e fai clic su **Crea il
  progetto**.

Ora la finestra mostra il progetto. A sinistra, il riquadro **Menu e titoli** mostra i due menu del
modello (**Menu principale** e **Capitoli**) come miniature e, sotto, il suo titolo, **Film**, che non ha
ancora un video: c'è scritto **(da scegliere)**, ed è uno **slot**, che ne aspetta uno. Al centro, il menu
principale è aperto nell'editor.

## 2. Aggiungi il tuo video

Come preferisci:

* fai clic su **Aggiungi video** nella barra degli strumenti, poi scegli il tuo file;
* trascina il file video dal tuo gestore di file e rilascialo nella finestra;
* fai doppio clic sullo slot **Film** nel riquadro di sinistra e scegli il file.

BDStyler **analizza** subito il video: la durata, l'immagine, le tracce audio, i sottotitoli e i
capitoli. Poi il titolo mostra un pallino colorato nel riquadro di sinistra, e il risultato a parole nella
scheda **Titolo**, a destra:

| Pallino | A parole | Significato |
|---|---|---|
| grigio | ○ **video da scegliere** | uno slot che aspetta ancora il suo video (ambra per il prossimo da riempire) |
| verde | ✓ **conforme** | il video può andare sul disco così com'è |
| ambra | ↻ **da convertire** | il video verrà convertito nel formato Blu-ray durante la creazione del disco (il caso abituale: non c'è niente da fare) |
| ambra | ⚠ **copia forzata** | il video viene copiato anche se non supera i controlli di una copia, perché hai selezionato **Forza la copia** (vedi [Video e titoli](05-videos-and-titles.md#riproduzione)) |
| rosso | ✗ **nessuna traccia video** | il file non contiene alcuna immagine che BDStyler possa usare: vedi [Quando qualcosa non va](11-troubleshooting.md#un-video-non-ha-una-traccia-video) |
| rosso | ✗ **copia forzata impossibile** | il disco non può accettare quel video così com'è, la compilazione si interromperebbe (vedi [Video e titoli](05-videos-and-titles.md#riproduzione)) |
| grigio | ? **non analizzato** | ffprobe non è riuscito a leggere il file, oppure ffmpeg non viene trovato: vedi [Quando qualcosa non va](11-troubleshooting.md#un-video-non-è-stato-analizzato) |

Il menu **Capitoli** del modello ha sei pulsanti dei capitoli. Se il tuo video non ha capitoli propri,
BDStyler ne crea sei, distribuiti in modo uniforme sulla sua durata, così che ogni pulsante porti da
qualche parte. Al passo 5 li sistemerai meglio.

## 3. Salva il progetto

Premi **Ctrl+S** (o fai clic sull'icona del dischetto, in alto nella finestra). Scegli la cartella del tuo
video e un nome, come `Il nostro film.bdstyler`. Da qui in avanti, **Ctrl+S** salva con un solo tasto. In
alto, sotto il nome del progetto, **Salvato** o **Modifiche non salvate** indica se tutto è salvato.

> [!TIP]
> Se BDStyler o il computer si fermano prima che tu abbia salvato, BDStyler ti restituisce il tuo lavoro
> al successivo avvio: salva una copia delle modifiche non salvate ogni minuto.

## 4. Scrivi i tuoi testi

Il menu principale mostra **TITOLO DEL FILM** e **Slogan, anno o regista**.

1. Fai doppio clic su **TITOLO DEL FILM**: a destra, la scheda **Proprietà** mostra il testo, con il
   cursore nel campo **Contenuto**. Digita il titolo del tuo film.
2. Fai lo stesso con la riga sotto, oppure eliminala: fai clic una volta su di essa e premi **Canc**.
3. Per spostare un elemento, trascinalo con il mouse; per ridimensionarlo, trascina uno dei quadratini
   che lo circondano.

Tutto si può annullare: **Ctrl+Z** annulla, **Ctrl+Y** ripete (**Ctrl+Maiusc+Z** su Linux e su un Mac), quanti passi
indietro vuoi.

Se vuoi, metti una foto come sfondo del menu: fai clic sulla riga **Sfondo** in fondo ai
[livelli](06-menus.md#livelli), scegli **Immagine fissa** come **Tipo**, poi scegli un'immagine (JPEG o
PNG) con il pulsante **…**. Riempie il menu; [I menu](06-menus.md#lo-sfondo) spiegano le altre opzioni.

## 5. Sistema i capitoli

Fai clic sul titolo **Film** nel riquadro di sinistra: il riquadro di destra mostra la scheda **Titolo**.

![La scheda Titolo di un video: che cosa viene dopo, i suoi capitoli e le sue tracce audio e di sottotitoli con ciò che ciascuna diventerà sul disco](../../images/it/title-panel.webp)

In **Capitoli**, ogni riga è un capitolo con il suo istante di inizio (ore, minuti, secondi e
millisecondi, come `00:12:30.000`). Fai clic su un istante per modificarlo. I sei pulsanti del menu
**Capitoli** portano ai capitoli da 1 a 6, in ordine.

I nomi dei pulsanti non vengono dai capitoli: apri il menu **Capitoli** (fai clic su di esso nel
riquadro di sinistra), fai doppio clic su un pulsante e digita la sua nuova etichetta, come «La
cerimonia» al posto di «Capitolo 2».

## 6. Prova il disco

Premi **F5** (o fai clic su **Simulazione** in alto nella finestra): ora l'editor si comporta come un
lettore. La tastiera è il telecomando:

| Tasto | Tasto del telecomando |
|---|---|
| ↑ ↓ ← → | le frecce: passare da un pulsante all'altro |
| Invio | OK: confermare il pulsante evidenziato |
| Home | Top Menu: tornare al menu principale |
| Pag giù / Pag su | capitolo successivo / precedente, durante un titolo |
| Fine | saltare alla fine del titolo |

Il video in sé non viene mostrato: l'editor indica quale titolo e quale capitolo sarebbero in
riproduzione, e la barra di stato dice che cosa ha fatto ogni tasto. Verifica che **Riproduci** avvii il
film, che **Capitoli** mostri il menu dei capitoli, che ogni pulsante di capitolo avvii il capitolo
giusto e che **Indietro** torni indietro. Premi di nuovo **F5** per tornare alla modifica. [Provare il
disco](08-trying-the-disc.md) racconta di più.

## 7. Crea il disco

Fai clic su **Compila** nella barra degli strumenti (o premi **Ctrl+Maiusc+B**). Si apre la finestra
**Compila il disco**:

![La finestra Compila il disco una volta scritto il disco: le verifiche, il registro e i pulsanti che aprono la cartella, diagnosticano o masterizzano il disco](../../images/it/compile-dialog.webp)

* **Cartella del disco** e **Immagine ISO**: BDStyler le propone accanto al progetto. Lascia selezionata
  **Crea anche un'immagine ISO (UDF 2.50, riletta e verificata)**: è l'immagine che si masterizza.
* **Disco**: **BD-25** per un disco da 25 GB, il più comune; **BD-50** per 50 GB. Qui lascia **BD-25**.
  (Dalla 2.6.0, l'elenco ha anche **DVD-5 AVCHD** e **DVD-9 AVCHD**, per creare il disco su un DVD, come
  esperimento: [Dischi AVCHD su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale).)
* **Video**: lascia **Qualità standard (CRF 19)**.
* **Verifiche**: leggi questo elenco. Una riga segnata con ✗, in rosso, blocca il disco e dice perché; ⚠
  è un avviso da leggere, ✓ una buona notizia. [Creare il disco](09-making-the-disc.md#le-verifiche)
  spiega ogni caso. Con questo modello, due righe ⚠ dicono che i menu a comparsa e le immagini dei video nei
  pulsanti sono sperimentali: è previsto, e non c'è niente da correggere.

Fai clic su **Compila**. La barra mostra l'avanzamento, il passaggio in corso, il tempo trascorso e il
tempo rimanente. Nel frattempo puoi continuare a usare il computer. **Annulla la compilazione** ferma
tutto e cancella ciò che è stato scritto.

Quando la finestra indica **Completato.**, il disco esiste sul tuo disco fisso e compaiono tre pulsanti:

* **Diagnostica il disco** rilegge il disco con verifiche indipendenti dal modo in cui è stato scritto.
  Usalo: richiede un minuto e individua i problemi prima della masterizzazione. Questa finestra allora si
  chiude.
* **Apri la cartella** mostra la cartella del disco.
* **Masterizza il disco…** apre la finestra di masterizzazione con l'immagine ISO.

## 8. Masterizza

1. Metti un **BD-R** vergine o un **BD-RE** nel masterizzatore (vedi [quale disco
   comprare](10-burning.md#quale-disco-comprare)).
2. Fai clic su **Masterizza il disco…**. Dopo una diagnostica, usa invece **File › Masterizza un'immagine
   ISO** e scegli l'immagine ISO che hai appena creato. La finestra trova da sola il masterizzatore e il
   disco; se non mostra niente, aspetta qualche secondo o fai clic su **Aggiorna**.
3. Lascia **Velocità: Automatica**, **Copie: 1**, **Verifica il disco dopo la masterizzazione** ed
   **Espelli il disco alla fine**.
4. Fai clic su **Masterizza**.

![La finestra Masterizza il disco durante la scrittura: il masterizzatore e il suo BD-R vergine, la velocità, la verifica e l'espulsione, l'avanzamento e il registro](../../images/it/burn-dialog.webp)

Il primo megabyte può richiedere mezzo minuto, mentre il masterizzatore regola il suo laser. Poi
BDStyler scrive il disco, lo chiude, lo rilegge per intero per confrontarlo con l'immagine e lo espelle.
**Non scollegare il masterizzatore e non lasciare che il computer vada in sospensione** durante la
masterizzazione: un BD-R la cui scrittura è stata interrotta è perso.

Più avanti, per masterizzare lo stesso disco per degli amici, porta **Copie** al numero di dischi voluti
([Masterizzare più copie](10-burning.md#masterizzare-più-copie)); per riesaminare un disco masterizzato
in precedenza, fai clic su **Verifica un disco** ([Verificare un disco](10-burning.md#verificare-un-disco)).

## 9. Guardalo

Metti il disco nel tuo lettore Blu-ray. Il menu principale dovrebbe comparire da solo. Prova ogni
pulsante, i capitoli e il tasto **Top Menu** durante il film.

Qualcosa non funziona come ti aspettavi? [Quando qualcosa non va](11-troubleshooting.md) elenca le cause
comuni, e il tuo riscontro aiuta molto BDStyler: finora solo due lettori hanno letto i suoi dischi.

Avanti: [La finestra](04-the-window.md), per scoprire tutto ciò che offre l'interfaccia.
