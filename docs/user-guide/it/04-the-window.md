# 4. La finestra

![La finestra di BDStyler: la barra multifunzione in alto, i menu e i titoli a sinistra, un menu in modifica al centro e le proprietà del pulsante selezionato a destra](../../images/main-window.png)

Dall'alto in basso e da sinistra a destra, la finestra contiene:

1. l'**intestazione**, nel colore principale: salvare, annullare e ripetere, il nome del progetto e se è
   salvato, e la casella **Cerca un comando**;
2. la **barra multifunzione**: schede di comandi, raggruppati per attività;
3. il riquadro **Menu e titoli**, a sinistra, con l'**indicatore delle dimensioni** sopra i titoli e, sotto
   di essi, l'**elenco dei livelli**: gli elementi del menu aperto, quello davanti in alto;
4. l'**editor**, al centro: il menu su cui lavori, come lo mostrerà il televisore;
5. il riquadro **Proprietà** o **Titolo**, a destra;
6. la **barra di stato**, in basso: messaggi, l'**indicatore delle dimensioni**, i pulsanti di modifica e
   di simulazione, e lo zoom.

## L'intestazione

* **Salva** (l'icona del dischetto, **Ctrl+S**), **Annulla** (**Ctrl+Z**) e **Ripeti** (**Ctrl+Y**;
  **Ctrl+Maiusc+Z** su Linux).
* Il nome del progetto, seguito da un'indicazione delle modifiche non salvate.
* **Cerca un comando** (**Alt+Q**): digita qualche lettera di ciò che vuoi fare («masterizza»,
  «tavolozza», «griglia») e premi **Invio**. Così si trova qualsiasi comando della barra multifunzione.

## La barra multifunzione

La barra multifunzione ha otto schede. Quando la finestra è stretta, un gruppo si riduce a un solo
pulsante che lo apre. **Ctrl+F1** nasconde la barra multifunzione per lasciare più spazio al menu;
premilo di nuovo per farla tornare. Il cambio di scheda è animato, a meno che il tuo sistema disattivi le
animazioni.

### File

**File** apre la **vista File**, che occupa tutta la finestra (premi **Esc**, o fai clic su **Torna al
progetto**, per tornare). Le sue pagine:

* **Home**: i modelli, per iniziare un progetto con un clic, e i tuoi progetti recenti.
* **Nuovo**: tutti i modelli, con ciò che contengono e le loro combinazioni di colori; **Crea il
  progetto** lo crea. **Importa un modello…** aggiunge un modello che qualcuno ti ha dato (un file
  `.bdtemplate`).
* **Apri**: i tuoi progetti recenti (dieci al massimo) e **Apri un progetto…**.
* **Informazioni**: il progetto in sintesi: il suo **Percorso**, il suo **Stato**, il suo **Tipo di
  disco**, il suo **Nome del volume**, ciò che il disco riproduce per primo (**All'avvio del disco**: il
  menu principale, o un titolo), il numero di **Menu** e di **Titoli**, e **Apri la cartella del
  progetto**.
* **Aiuto**: i collegamenti di aiuto, come nella scheda **Aiuto**.

A sinistra, sotto le pagine, ci sono i comandi **Salva**, **Salva con nome**, **Salva come modello**,
**Compila il disco**, **Masterizza un'immagine ISO**, **Masterizza una cartella del disco**,
**Diagnostica un disco**, **Preferenze** ed **Esci**.

### Home

I comandi di tutti i giorni:

| Gruppo | Comandi |
|---|---|
| **Appunti** | **Incolla**, **Taglia**, **Copia**, **Duplica** |
| **Menu** | **Nuovo menu**, **Rinomina**, **Elimina**, **Menu principale** (rende il menu aperto il menu principale) |
| **Inserisci** | **Testo**, **Immagine**, **Forma** (con l'elenco delle forme), **Pulsante** |
| **Disponi** | **Allinea** (un elenco di allineamenti), **Porta in primo piano**, **Porta in secondo piano**, **Porta avanti**, **Porta indietro**, **Raggruppa**, **Separa** |
| **Modifica** | **Seleziona tutto**, **Elimina** |
| **Video** | **Aggiungi video** |
| **Disco** | **Compila** |

### Inserisci

**Elementi** (**Testo**, **Immagine**, **Forma**, **Pulsante**), **Menu** (**Nuovo menu**) e **Video**
(**Aggiungi video**): tutto ciò che aggiunge qualcosa al progetto.

### Progettazione

| Gruppo | Comandi |
|---|---|
| **Sfondo** | **Colore di sfondo**, **Immagine di sfondo** |
| **Colori** | **Tavolozza dei colori**: cambiare un colore ovunque, o passare a un'altra combinazione di colori del modello |
| **Navigazione** | **Navigazione automatica**: calcola a quale pulsante portano le frecce del telecomando |
| **Menu** | **Rinomina**, **Elimina**, **Menu principale** |

### Titoli

| Gruppo | Comandi |
|---|---|
| **Video** | **Aggiungi video**, **Rimuovi gli slot vuoti** (i titoli ancora senza video e i pulsanti che portano a essi) |
| **Titolo selezionato** | **Scegli il video**, **Analizza di nuovo**, **Rapporto di analisi**, **Rinomina**, **Elimina**, **Riproduci all'avvio del disco** (premuto sul titolo che avvia il disco) |

### Disco

| Gruppo | Comandi |
|---|---|
| **Creazione** | **Compila** (**Ctrl+Maiusc+B**), **Masterizza un'immagine**, **Masterizza una cartella** |
| **Verifica** | **Diagnostica** |
| **Impostazioni** | **Preferenze** |

### Visualizza

| Gruppo | Comandi |
|---|---|
| **Modalità** | **Modifica**, **Simulazione** (**F5**) |
| **Mostra** | **Griglia** (**Ctrl+'**), **Magnetismo**, **Zone di sicurezza**, **Collegamenti di navigazione**, **Numeri dei pulsanti**, **Righelli e guide** (**Ctrl+R**) |
| **Guide e griglia** | **Cancella guide**, **Passo della griglia**: 5, 10, 20 o 40 pixel |
| **Stato dei pulsanti** | **Normale**, **Selezionato**, **Attivato**: mostra tutti i pulsanti del menu in quello stato |
| **Zoom** | **Adatta** (**Ctrl+0**), **Ingrandisci**, **Riduci**, **100 %** (**Ctrl+1**) |
| **Riquadri** | **Menu e titoli**, **Livelli**, **Proprietà**, **Comprimi la barra multifunzione** (**Ctrl+F1**) |
| **Interfaccia** | **Colore principale**, **Interfaccia classica (legacy)** |

### Aiuto

**Documentazione** (**F1** su Windows e Linux), **Ultima versione**, **Segnala un problema**, **Cartella
del registro**, **Informazioni su BDStyler** e **Informazioni su Qt**. Vedi [Quando qualcosa non
va](11-troubleshooting.md#ottenere-aiuto).

## Il riquadro Menu e titoli

A sinistra compaiono prima i **menu**, in immagini numerate: fai clic su uno per aprirlo nell'editor. Il
menu principale ha una ★ davanti al nome. Sotto, i **titoli**: ciascuno con il suo simbolo (✓, ↻, ⚠, ✗, ? o
○, spiegati in [Video e titoli](05-videos-and-titles.md#lanalisi-di-un-video)), la sua durata e il suo
numero di capitoli; il titolo che avvia il disco dice anche **avvia il disco**
([Riproduci](05-videos-and-titles.md#riproduci)). Fai clic su un titolo per vedere il riquadro **Titolo**
a destra; fai doppio clic su uno slot (un titolo senza video) per sceglierne il video.

Sopra i titoli, l'**indicatore delle dimensioni** dice quanto può riempirsi il disco
([qui sotto](#lindicatore-delle-dimensioni)).

Sotto i titoli, l'**elenco dei livelli** ha una riga per ogni elemento del menu aperto, quello davanti in
alto, con un occhio per nasconderlo e un lucchetto per proteggerlo. Fai clic su una riga per selezionare
l'elemento nell'editor, fai doppio clic sul suo nome per rinominarlo, trascinala per cambiarne il posto
nella pila. La [sezione Livelli dei menu](06-menus.md#livelli) dice tutto in proposito. **Visualizza ›
Riquadri › Livelli** lo mostra o lo nasconde; le barre di divisione tra le tre parti del riquadro si
possono trascinare.

## L'editor

Il menu viene mostrato alla dimensione di un menu Blu-ray, 1920 × 1080 pixel (1280 × 720 su un disco 720p,
un formato sperimentale), ridotto o ingrandito per
stare nella finestra: lo zoom cambia la vista, mai il menu. Fai clic su un elemento per selezionarlo;
**Ctrl**+clic ne seleziona più di uno; trascina su una parte vuota del menu per selezionare tutto ciò che
sta dentro un rettangolo. Un clic destro apre i comandi che si applicano a ciò che c'è sotto il mouse.
[I menu](06-menus.md) spiegano tutto ciò che puoi fare qui.

## Il riquadro di destra

* **Proprietà**, quando l'editor è attivo: le proprietà dell'elemento selezionato (un testo, un'immagine,
  una forma, un pulsante), o del menu stesso quando non c'è niente di selezionato.
* **Titolo**, quando un titolo è selezionato nel riquadro di sinistra.

## La barra di stato

A sinistra, messaggi: ciò che un comando ha appena fatto, ciò che fa la simulazione. A destra:
l'**indicatore delle dimensioni**, i pulsanti **Modifica** e **Simulazione** e poi lo zoom: **−**, un
cursore, **+** e il pulsante che adatta il menu alla finestra.

## L'indicatore delle dimensioni

L'indicatore delle dimensioni ti dice, mentre lavori, quanto può riempirsi il disco, senza aprire la
finestra **Compila il disco**. Lo trovi due volte, e mostra sempre la stessa cosa: nella barra di stato e
sopra l'elenco dei titoli (nell'interfaccia classica, sopra l'albero del progetto). Dice per esempio **≤
18,4 GB / BD-25**: il disco può occupare *fino a* 18,4 GB, su un BD-25. Segue ciò che fai un attimo dopo
l'ultima modifica: aggiungere o eliminare un titolo, analizzare un video, scegliere una musica per un menu,
cambiare il disco o il video.

* **La dimensione è un limite superiore, mai una promessa.** Prima che i video vengano convertiti,
  BDStyler non può sapere quanto spazio occuperanno. Con **Qualità standard** e **Alta qualità** conta ogni
  film alla velocità più alta che il Blu-ray consente (40 Mbit/s); il disco reale di solito è molto più
  piccolo. Il prezzo di tanta prudenza: circa 75 minuti di video si leggono già come più di quanto un BD-25
  *possa* contenere. Per questo il testo dice **≤** e la barra è **tratteggiata**. Con **Adattato al
  disco**, i video vengono convertiti alla velocità media calcolata per riempire il disco: la dimensione
  mostrata è quella del disco così calcolato, e la barra è piena.
* **Il colore** dice quanta parte del disco occupa. **Verde**: fino al 90 % del suo spazio. **Ambra**: oltre il 90 %
  — non è ancora stato masterizzato nessun disco riempito quasi al limite della capacità (vedi
  [Compatibilità e limiti](../../advanced-guide/10-compatibility-and-limits.md#burning)), quindi tieni un
  po' di margine —, oppure più di quanto contiene il disco scelto ma meno di quanto conterrebbe un BD-50.
  **Rosso**: nemmeno un BD-50 potrebbe contenerlo. Un video adattato a un disco che riempie occupa circa il
  97 % del disco, quindi appare ambra.
* **Dimensione sconosciuta**, con una barra vuota: BDStyler non ha ancora un numero. Passa il mouse
  sull'indicatore per vedere perché: un titolo non è stato analizzato (**Analizza di nuovo**), la durata
  della musica di un menu non è nota, oppure il progetto non si può ancora compilare (un titolo senza
  video, un menu senza pulsanti…): il suggerimento dà il primo problema.
* **Il suggerimento** dice tutto questo a parole: la dimensione, come verranno convertiti i video, che cosa
  darebbe **Adattato al disco** quando la dimensione può essere troppa (la sua velocità media), un avviso
  quando quella velocità è troppo bassa per l'alta definizione, e la cautela su un disco quasi pieno. Le
  prime righe sono quelle delle **Verifiche** della finestra **Compila il disco** ([Creare il
  disco](09-making-the-disc.md#le-verifiche)).

**Fai clic sull'indicatore** per scegliere il **Tipo di disco** (**BD-25** o **BD-50**) e la **Qualità del
video** (**Qualità standard**, **Alta qualità** o **Adattato al disco**) senza aprire la finestra: il
numero cambia subito. Ogni scelta è un passo che **Annulla** ripristina. L'indicatore è disattivato, con il
motivo nel suggerimento, mentre la finestra **Compila il disco** è aperta: chiudi la finestra per cambiare
il disco.

In una finestra stretta, o in una lingua dalle parole lunghe, la barra di stato non ha spazio per
l'indicatore accanto ai pulsanti di vista e allo zoom: lascia la barra invece di comprimerli, e torna
quando allarghi la finestra. Quello sopra i titoli dice intanto la stessa cosa. Si fa da parte anche
mentre la barra di stato mostra un messaggio che finirebbe tagliato, come i tasti della simulazione, e torna
quando il messaggio sparisce.

L'indicatore conta un disco come verrà realmente scritto, non come uno in **Modalità bozza**.

## L'interfaccia classica

![L'interfaccia classica con lo stesso progetto: una barra dei menu, barre degli strumenti, l'albero del progetto a sinistra, il menu in una scheda e le proprietà a destra](../../images/legacy-window.png)

BDStyler offre anche la finestra delle sue versioni precedenti: una barra dei menu, barre degli strumenti
e riquadri laterali (l'albero del progetto, i livelli, le proprietà, il titolo). L'[indicatore delle
dimensioni](#lindicatore-delle-dimensioni) è sopra l'albero del progetto e nella barra di stato. Sceglila
con **Visualizza › Interfaccia classica (legacy)**, oppure in **File › Preferenze**; torna indietro con **Visualizza ›
Interfaccia moderna**. Il cambio è immediato: il progetto resta aperto con le sue modifiche non salvate e
la sua cronologia di annullamento.

Ogni comando esiste nelle due interfacce. In quella classica:

| Menu | Contiene |
|---|---|
| **File** | **Nuovo progetto…**, **Apri…**, **Progetti recenti**, **Salva**, **Salva con nome…**, **Salva come modello…**, **Compila il disco…**, **Diagnostica un disco…**, **Masterizza un'immagine ISO…**, **Masterizza una cartella del disco…**, **Esci** |
| **Modifica** | **Annulla**, **Ripeti**, **Taglia**, **Copia**, **Incolla**, **Duplica**, **Elimina**, **Seleziona tutto**, **Allinea**, **Raggruppa**, **Separa**, i quattro comandi di impilamento, **Preferenze…** |
| **Menu** | **Nuovo menu**, **Rinomina il menu…**, **Elimina il menu**, **Imposta come menu principale**, **Aggiungi** (testo, immagine, forma, pulsante), **Sfondo** (colore, immagine), **Tavolozza dei colori…**, **Navigazione automatica dei pulsanti** |
| **Titoli** | **Aggiungi video…**, **Rimuovi gli slot vuoti** |
| **Visualizza** | lo zoom, **Griglia**, **Magnetismo**, **Zone di sicurezza**, **Collegamenti di navigazione**, **Numeri dei pulsanti**, **Righelli e guide**, **Cancella guide**, **Passo della griglia**, i tre stati dei pulsanti, **Modalità simulazione (telecomando)**, i riquadri, **Interfaccia moderna** |
| **Aiuto** | **Documentazione online**, **Ultima versione online**, **Segnala un problema…**, **Apri la cartella del registro**, **Informazioni su BDStyler**, **Informazioni su Qt** |

I comandi di un titolo (sceglierne il video, rianalizzarlo, rinominarlo, eliminarlo, riprodurlo all'avvio
del disco) si trovano nel menu che si apre con un clic destro sul titolo nell'albero del progetto.

Il [riferimento dei comandi](../../reference/commands.md) (in inglese) elenca ogni comando con la sua
posizione nelle due interfacce e la sua scorciatoia.

Avanti: [Video e titoli](05-videos-and-titles.md).
