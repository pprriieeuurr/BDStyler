# 6. I menu

Un menu è una schermata del disco: uno sfondo e, sopra, testi, immagini, forme e pulsanti. Lo disegni
come una diapositiva: fare clic, trascinare, digitare. Questo capitolo copre tutto tranne i pulsanti, che
hanno [un capitolo a sé](07-buttons.md).

## Gestire i menu

* **Home › Nuovo menu** aggiunge un menu vuoto.
* **Home › Rinomina** e **Home › Elimina** agiscono sul menu mostrato dall'editor (anche in
  **Progettazione › Menu**, e con un clic destro su un menu nel riquadro di sinistra).
* **Home › Menu principale** rende il menu mostrato il **menu principale**: quello che il disco mostra
  all'avvio, quello che il tasto **Top Menu** del telecomando mostra di nuovo e a cui porta «torna al menu
  principale». Il menu principale ha una ★ nel riquadro di sinistra. Un disco ne ha sempre uno: il primo
  menu, a meno che tu non ne scelga un altro.

Un disco può avere tutti i menu che vuoi: uno per i capitoli, uno per le lingue, uno per gli extra… I
pulsanti portano dall'uno all'altro.

## Le proprietà di un menu

Fai clic su una parte vuota del menu (o premi **Esc**): il riquadro **Proprietà** mostra il menu stesso.

* **Nome**: il nome del menu in BDStyler. Lo spettatore non lo vede.
* **Risoluzione**: **1920 × 1080**, la dimensione di ogni menu Blu-ray che BDStyler masterizza. Un
  progetto fatto con una vecchia versione di BDStyler può avere menu da 1280 × 720: si aprono, ma non si
  possono masterizzare. Scegli 1920 × 1080 per loro e poi risistema i loro elementi.
* **Pulsante predefinito**: il pulsante evidenziato quando compare il menu; **(primo pulsante)**
  significa il primo pulsante del menu.
* **Sfondo** e **Musica**: vedi sotto.

## Lo sfondo

**Progettazione › Colore di sfondo** e **Progettazione › Immagine di sfondo**, oppure il gruppo
**Sfondo** delle proprietà del menu, dove **Tipo** offre:

* **Tinta unita**: un solo colore per tutto il menu.
* **Immagine fissa**: un'immagine (PNG, JPEG, BMP, GIF, WebP o TIFF), con un **Adattamento**:
  * **Riempi (ritaglia)**: l'immagine riempie il menu; ciò che sporge dalla forma 16:9 viene tagliato.
  * **Adatta**: l'immagine viene mostrata intera, con il colore di sfondo intorno se la sua forma non è
    16:9.
  * **Allunga**: l'immagine viene stirata fino al menu, deformata se necessario.
* **Video in loop**: viene offerto, ma **non viene ancora masterizzato**: il disco usa al suo posto il
  colore di sfondo, e le verifiche lo dicono.

Risultato migliore: un'immagine di 1920 × 1080 pixel, o più grande, con la forma 16:9.

## La musica

Un menu può riprodurre musica mentre viene mostrato. Nel gruppo **Musica** delle proprietà del menu,
**Scegli…** prende un file audio (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Rimuovi** lo
toglie; un menu senza musica è silenzioso.

La musica suona in loop finché il menu viene mostrato. Una musica breve viene ripetuta di seguito fino a
durare almeno cinque minuti.

> [!WARNING]
> **La musica dei menu è sperimentale.** Sull'unico lettore che l'ha riprodotta, ogni volta che la musica
> ricominciava lo schermo diventava nero per qualche secondo e l'evidenziazione tornava al primo
> pulsante. La versione 1.0 cambia il modo in cui il disco la gestisce, ma da allora nessun lettore l'ha
> riprodotta. Provala prima su un disco riscrivibile.

## Aggiungere elementi

La scheda **Inserisci** (o il gruppo **Inserisci** di **Home**) aggiunge:

| Elemento | Che cos'è | Scorciatoia |
|---|---|---|
| **Testo** | una riga o un paragrafo di testo | **T** |
| **Immagine** | un file immagine: un logo, una foto, un disegno con trasparenza (PNG) | |
| **Forma** | una forma colorata: Rettangolo, Ellisse, Triangolo, Rombo, Pentagono, Esagono, Ottagono, Stella, Cuore, Freccia, Gallone, Parallelogramma, Croce, Striscione, Fumetto | |
| **Pulsante** | qualcosa che lo spettatore può confermare: vedi [I pulsanti](07-buttons.md) | **B** |

Il nuovo elemento compare al centro della parte del menu che vedi, selezionato: le sue proprietà sono a
destra.

## Selezionare, spostare, ridimensionare

* **Fai clic** su un elemento per selezionarlo. **Ctrl**+clic aggiunge un elemento alla selezione, o lo
  toglie. Trascina su una parte vuota del menu per selezionare tutti gli elementi di un rettangolo.
  **Ctrl+A** seleziona tutto; **Esc** non seleziona niente.
* **Trascina** un elemento selezionato per spostarlo. I **tasti freccia** lo spostano di un pixel,
  **Maiusc**+frecce di dieci.
* **Trascina una maniglia** (i quadratini intorno alla selezione) per ridimensionarlo.
* **Canc** elimina la selezione.
* **Fai doppio clic** su un elemento per andare al suo campo principale nel riquadro **Proprietà** (il
  testo di un testo, l'etichetta di un pulsante).

### Posizioni esatte

Il gruppo **Geometria** delle proprietà dà la posizione (**X**, **Y**: l'angolo in alto a sinistra, in
pixel, a partire dall'angolo in alto a sinistra del menu) e la dimensione (**Larghezza**, **Altezza**)
dell'elemento. Digita i numeri per una composizione esatta. Il menu misura 1920 × 1080 pixel.

### Visibile e bloccato

* **Visibile**: deselezionalo per nascondere un elemento. Un elemento nascosto non viene mostrato
  nell'editor né masterizzato. Utile per provare una variante senza cancellare niente.
* **Bloccato**: un elemento bloccato non si può spostare né ridimensionare per errore, per esempio
  un'immagine di sfondo.

## Disporre

### Allineare e distribuire

**Home › Allinea** apre l'elenco:

* **Allinea a sinistra**, **Centra orizzontalmente**, **Allinea a destra**;
* **Allinea in alto**, **Centra verticalmente**, **Allinea in basso**;
* **Distribuisci orizzontalmente**, **Distribuisci verticalmente**: spazi uguali tra tre o più elementi;
  i due elementi alle estremità non si muovono.

Gli allineamenti si applicano a tutta la selezione. Un elemento da solo si allinea al menu: **Centra
orizzontalmente** lo mette al centro dello schermo.

### Impilare

Gli elementi stanno uno sopra l'altro, l'ultimo aggiunto in cima. Per cambiarlo:

| Comando | Scorciatoia |
|---|---|
| **Porta in primo piano** | **Ctrl+Maiusc+]** |
| **Porta avanti** (di un livello) | **Ctrl+]** |
| **Porta indietro** (di un livello) | **Ctrl+[** |
| **Porta in secondo piano** | **Ctrl+Maiusc+[** |

### Griglia, magnetismo e zone di sicurezza

Nella scheda **Visualizza**:

* **Griglia** (**Ctrl+'**) disegna una griglia sul menu, per allineare a occhio.
* **Magnetismo**: gli elementi spostati o ridimensionati si fermano a passi di dieci pixel.
* **Zone di sicurezza**: due cornici. Alcuni televisori tagliano i bordi dell'immagine: tieni i pulsanti
  dentro la cornice esterna (il 93 % dello schermo, la zona «azione») e i testi dentro quella interna (il
  90 %, la zona «titolo»).

Niente di tutto questo viene masterizzato: ti aiutano solo nell'editor.

## Copiare, incollare, duplicare

* **Ctrl+C**, **Ctrl+X** e **Ctrl+V** copiano, tagliano e incollano elementi, all'interno di un menu, da
  un menu all'altro, e persino tra due progetti aperti in due finestre di BDStyler.
* **Ctrl+D** duplica la selezione, leggermente spostata.
* Tutto si può annullare con **Ctrl+Z**, quante volte vuoi, e ripetere con **Ctrl+Y**.

## I testi

Le proprietà di un testo:

* **Contenuto**: il testo stesso; **Invio** inizia una nuova riga.
* **Carattere**, **Dimensione**, **Grassetto**, **Corsivo**.
* **Colore**: fai clic sul campione per scegliere un colore, con la sua opacità.
* **Allineamento**: **Sinistra**, **Centrato** o **Destra**, all'interno della cornice del testo. Il testo
  inizia in cima alla sua cornice.

I caratteri sono quelli del tuo computer. Il menu viene disegnato come immagini durante la creazione del
disco, quindi il lettore non ha bisogno di alcun carattere; ma un progetto aperto su un altro computer che
non ha il carattere ne mostra un altro.

## Le immagini

* **File**: l'immagine, con **Sfoglia**. Le immagini con trasparenza (PNG) la mantengono.
* **Adattamento**: **Riempi (ritaglia)**, **Adatta** o **Allunga**, come per lo sfondo.

## Le forme

* **Forma**: una delle quindici forme.
* **Riempimento**: il colore dell'interno, con la sua opacità: un rettangolo scuro semitrasparente dietro
  un testo lo rende leggibile su qualsiasi foto.
* **Contorno** e **Spessore**: il bordo.
* **Raggio degli angoli**: angoli arrotondati, per rettangoli e fumetti.
* **Rotazione**: 0, 90, 180 o 270 gradi, per puntare una freccia o un gallone in un'altra direzione.

## I colori di tutto il progetto

**Progettazione › Tavolozza dei colori** elenca ogni colore usato dai menu, ciascuno con ciò che dipinge,
e un'anteprima di un menu.

![La tavolozza dei colori di una serie: le tre combinazioni di colori del suo modello, ogni colore dei menu con ciò che dipinge, e il menu principale con quei colori](../../images/color-palette.png)

* Fai clic su un colore per cambiarlo: cambia **ovunque** venga usato, in ogni menu, e ogni elemento
  mantiene la sua opacità.
* In un progetto creato da un modello vengono offerte anche le **Combinazioni di colori** del modello: un
  clic ridipinge tutti i menu con un'altra combinazione. Un elemento che hai dipinto tu di un altro colore
  lo mantiene.

Tutta la modifica si annulla con un solo **Ctrl+Z**.

## Salvare i tuoi menu come modello

**File › Salva come modello** salva i menu del progetto, con le loro immagini e la loro musica, come un
tuo modello. Viene poi offerto nelle pagine **Home** e **Nuovo**, accanto ai modelli di BDStyler. Vedi
[Templates](../../advanced-guide/05-templates.md) (in inglese) per dare un modello a qualcun altro.

Avanti: [I pulsanti](07-buttons.md).
