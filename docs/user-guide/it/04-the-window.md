# 4. La finestra

![La finestra di BDStyler: la barra multifunzione in alto, i menu e i titoli a sinistra, un menu in modifica al centro e le proprietà del pulsante selezionato a destra](../../images/main-window.png)

Dall'alto in basso e da sinistra a destra, la finestra contiene:

1. l'**intestazione**, nel colore principale: salvare, annullare e ripetere, il nome del progetto e se è
   salvato, e la casella **Cerca un comando**;
2. la **barra multifunzione**: schede di comandi, raggruppati per attività;
3. il riquadro **Menu e titoli**, a sinistra;
4. l'**editor**, al centro: il menu su cui lavori, come lo mostrerà il televisore;
5. il riquadro **Proprietà** o **Titolo**, a destra;
6. la **barra di stato**, in basso: messaggi, i pulsanti di modifica e di simulazione, e lo zoom.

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
  disco**, il suo **Nome del volume**, il numero di **Menu** e di **Titoli**, e **Apri la cartella del
  progetto**.
* **Aiuto**: i collegamenti di aiuto, come nella scheda **Aiuto**.

A sinistra, sotto le pagine, ci sono i comandi **Salva**, **Salva con nome**, **Salva come modello**,
**Compila il disco**, **Masterizza un'immagine ISO**, **Diagnostica un disco**, **Preferenze** ed
**Esci**.

### Home

I comandi di tutti i giorni:

| Gruppo | Comandi |
|---|---|
| **Appunti** | **Incolla**, **Taglia**, **Copia**, **Duplica** |
| **Menu** | **Nuovo menu**, **Rinomina**, **Elimina**, **Menu principale** (rende il menu aperto il menu principale) |
| **Inserisci** | **Testo**, **Immagine**, **Forma** (con l'elenco delle forme), **Pulsante** |
| **Disponi** | **Allinea** (un elenco di allineamenti), **Porta in primo piano**, **Porta in secondo piano**, **Porta avanti**, **Porta indietro** |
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
| **Titolo selezionato** | **Scegli il video**, **Analizza di nuovo**, **Rapporto di analisi**, **Rinomina**, **Elimina** |

### Disco

| Gruppo | Comandi |
|---|---|
| **Creazione** | **Compila** (**Ctrl+Maiusc+B**), **Masterizza** |
| **Verifica** | **Diagnostica** |
| **Impostazioni** | **Preferenze** |

### Visualizza

| Gruppo | Comandi |
|---|---|
| **Modalità** | **Modifica**, **Simulazione** (**F5**) |
| **Mostra** | **Griglia** (**Ctrl+'**), **Magnetismo**, **Zone di sicurezza**, **Collegamenti di navigazione**, **Numeri dei pulsanti** |
| **Stato dei pulsanti** | **Normale**, **Selezionato**, **Attivato**: mostra tutti i pulsanti del menu in quello stato |
| **Zoom** | **Adatta** (**Ctrl+0**), **Ingrandisci**, **Riduci**, **100 %** (**Ctrl+1**) |
| **Riquadri** | **Menu e titoli**, **Proprietà**, **Comprimi la barra multifunzione** (**Ctrl+F1**) |
| **Interfaccia** | **Colore principale**, **Interfaccia classica (legacy)** |

### Aiuto

**Documentazione** (**F1** su Windows e Linux), **Ultima versione**, **Segnala un problema**, **Cartella
del registro**, **Informazioni su BDStyler** e **Informazioni su Qt**. Vedi [Quando qualcosa non
va](11-troubleshooting.md#ottenere-aiuto).

## Il riquadro Menu e titoli

A sinistra compaiono prima i **menu**, in immagini numerate: fai clic su uno per aprirlo nell'editor. Il
menu principale ha una ★ davanti al nome. Sotto, i **titoli**: ciascuno con il suo simbolo (✓, ↻, ✗, ? o
○, spiegati in [Video e titoli](05-videos-and-titles.md#lanalisi-di-un-video)), la sua durata e il suo
numero di capitoli. Fai clic su un titolo per vedere il riquadro **Titolo** a destra; fai doppio clic su
uno slot (un titolo senza video) per sceglierne il video.

## L'editor

Il menu viene mostrato alla dimensione di un menu Blu-ray, 1920 × 1080 pixel, ridotto o ingrandito per
stare nella finestra: lo zoom cambia la vista, mai il menu. Fai clic su un elemento per selezionarlo;
**Ctrl**+clic ne seleziona più di uno; trascina su una parte vuota del menu per selezionare tutto ciò che
sta dentro un rettangolo. Un clic destro apre i comandi che si applicano a ciò che c'è sotto il mouse.
[I menu](06-menus.md) spiegano tutto ciò che puoi fare qui.

## Il riquadro di destra

* **Proprietà**, quando l'editor è attivo: le proprietà dell'elemento selezionato (un testo, un'immagine,
  una forma, un pulsante), o del menu stesso quando non c'è niente di selezionato.
* **Titolo**, quando un titolo è selezionato nel riquadro di sinistra.

## La barra di stato

A sinistra, messaggi: ciò che un comando ha appena fatto, ciò che fa la simulazione. A destra: i pulsanti
**Modifica** e **Simulazione** e poi lo zoom: **−**, un cursore, **+** e il pulsante che adatta il menu
alla finestra.

## L'interfaccia classica

![L'interfaccia classica con lo stesso progetto: una barra dei menu, barre degli strumenti, l'albero del progetto a sinistra, il menu in una scheda e le proprietà a destra](../../images/legacy-window.png)

BDStyler offre anche la finestra delle sue versioni precedenti: una barra dei menu, barre degli strumenti
e riquadri laterali (l'albero del progetto, le proprietà, il titolo). Sceglila con **Visualizza ›
Interfaccia classica (legacy)**, oppure in **File › Preferenze**; torna indietro con **Visualizza ›
Interfaccia moderna**. Il cambio è immediato: il progetto resta aperto con le sue modifiche non salvate e
la sua cronologia di annullamento.

Ogni comando esiste nelle due interfacce. In quella classica:

| Menu | Contiene |
|---|---|
| **File** | **Nuovo progetto…**, **Apri…**, **Progetti recenti**, **Salva**, **Salva con nome…**, **Salva come modello…**, **Compila il disco…**, **Diagnostica un disco…**, **Masterizza un'immagine ISO…**, **Esci** |
| **Modifica** | **Annulla**, **Ripeti**, **Taglia**, **Copia**, **Incolla**, **Duplica**, **Elimina**, **Seleziona tutto**, **Allinea**, i quattro comandi di impilamento, **Preferenze…** |
| **Menu** | **Nuovo menu**, **Rinomina il menu…**, **Elimina il menu**, **Imposta come menu principale**, **Aggiungi** (testo, immagine, forma, pulsante), **Sfondo** (colore, immagine), **Tavolozza dei colori…**, **Navigazione automatica dei pulsanti** |
| **Titoli** | **Aggiungi video…**, **Rimuovi gli slot vuoti** |
| **Visualizza** | lo zoom, **Griglia**, **Magnetismo**, **Zone di sicurezza**, **Collegamenti di navigazione**, **Numeri dei pulsanti**, i tre stati dei pulsanti, **Modalità simulazione (telecomando)**, i riquadri, **Interfaccia moderna** |
| **Aiuto** | **Documentazione online**, **Ultima versione online**, **Segnala un problema…**, **Apri la cartella del registro**, **Informazioni su BDStyler**, **Informazioni su Qt** |

I comandi di un titolo (sceglierne il video, rianalizzarlo, rinominarlo, eliminarlo) si trovano nel menu
che si apre con un clic destro sul titolo nell'albero del progetto.

Il [riferimento dei comandi](../../reference/commands.md) (in inglese) elenca ogni comando con la sua
posizione nelle due interfacce e la sua scorciatoia.

Avanti: [Video e titoli](05-videos-and-titles.md).
