# 6. I menu

Un menu è una schermata del disco: uno sfondo e, sopra, testi, immagini, forme e pulsanti. Lo disegni
come una diapositiva: fare clic, trascinare, digitare. Questo capitolo copre tutto tranne i pulsanti, che
hanno [un capitolo a sé](07-buttons.md).

## Gestire i menu

* **Nuovo menu**, nella barra degli strumenti (oppure il pulsante **+** e la miniatura **Nuovo menu**
  nell'elenco dei menu, a sinistra), aggiunge un menu vuoto.
* Fai clic destro su un menu nel riquadro di sinistra: **Apri**, **Rinomina…** ed **Elimina** agiscono su
  di esso (**F2** e **Canc** rinominano ed eliminano il menu selezionato).
* **Duplica** (dalla 2.3.0), nello stesso menu del clic destro (oppure **Ctrl+D** appena fatto clic sul menu nel
  riquadro di sinistra), crea una copia del menu subito dopo di esso, con un numero dopo il nome (**Capitoli
  (2)**). La copia ha tutto ciò che ha il menu: sfondo, musica, guide, elementi e gruppi, pulsanti, la loro
  navigazione e il pulsante predefinito. Un pulsante che porta al proprio menu porta alla copia; gli altri
  collegamenti non cambiano, e nulla porta alla copia finché non la scegli per un pulsante o per la [fine di un
  titolo](05-videos-and-titles.md#riproduzione). Il menu principale resta lo stesso, e **Ctrl+Z** toglie la
  copia. La [ricerca dei comandi](04-the-window.md#la-barra-del-titolo) propone il comando come **Duplica il
  menu**. La copia di una pagina di un menu dei capitoli è un menu normale: **Aggiorna il menu dei capitoli**
  non la tocca.
* **Imposta come menu principale**, nello stesso menu del clic destro, lo rende il **menu principale**:
  quello che il disco mostra all'avvio (a meno che un titolo non avvii il disco:
  [Video e titoli](05-videos-and-titles.md#riproduzione)), quello che il tasto **Top Menu** del
  telecomando mostra di nuovo e a cui porta «torna al menu principale». Il menu principale ha una ★ nel
  riquadro di sinistra. Un disco ne ha sempre uno: il primo menu, a meno che tu non ne scelga un altro.
* **Cambiare l'ordine dei menu** (dalla 2.3.0): trascina l'immagine di un menu in un altro punto del riquadro di
  sinistra, oppure scegli **Sposta su** e **Sposta giù** nel suo menu del clic destro (**Sposta il menu in su**
  e **Sposta il menu in giù** nella [ricerca dei comandi](04-the-window.md#la-barra-del-titolo)). Appena fatto
  clic su un menu nel riquadro di sinistra, **Ctrl+↑** o **Ctrl+←** lo avvicina di un posto all'inizio,
  **Ctrl+↓** o **Ctrl+→** di un posto alla fine. Non cambia nient'altro: il menu principale resta lo stesso,
  ogni pulsante porta dove portava e **Ctrl+Z** rimette i menu al loro posto. Sul disco viene prima il menu
  principale, poi gli altri in questo ordine.

Un disco può avere tutti i menu che vuoi: uno per i capitoli, uno per le lingue, uno per gli extra… I
pulsanti portano dall'uno all'altro.

Il menu che il tasto **Pop-up** del telecomando apre sopra un film non è uno di questi: appartiene al suo
titolo ([più sotto](#il-menu-a-comparsa-di-un-titolo)).

**Le pagine di un menu dei capitoli.** Quando un titolo ha molti capitoli, **Genera il menu dei capitoli…** (sotto
i capitoli, nella scheda **Titolo**, [Video e titoli](05-videos-and-titles.md#capitoli)) crea le pagine al posto
tuo, dalla 2.2.0: ognuna è un menu a sé, chiamato «Pagina 1 — *Titolo*», «Pagina 2 — *Titolo*»… (il numero viene
per primo, perché il riquadro di sinistra, che taglia un nome lungo alla fine, permetta comunque di distinguere le
pagine), con un pulsante per ogni capitolo e, sotto, **Precedente**, **Indietro** e **Successivo** (niente
**Indietro** quando le pagine sono il menu del disco). Sono menu come gli altri, e puoi aprirli e modificarli
come vuoi. Che cosa sapere su di essi (non ancora provati su un lettore):

* Vengono aggiunti dopo il tuo ultimo menu, con l'aspetto del menu principale: sfondo, pulsanti e carattere
  vengono copiati. **La musica di un menu non viene copiata**, perché ogni pagina è un clip a sé. Un
  [video dietro il menu principale](#un-video-dietro-un-menu) viene invece copiato, e ogni pagina ha allora un
  clip a sé con quel video, che occupa spazio sul disco (la finestra **Genera** dice quanto).
* **Con Indietro, niente porta alla prima pagina**: metti un pulsante con l'azione **Vai a un menu** verso di
  essa nel menu in cui la vuoi ([Pulsanti](07-buttons.md)). Con le pagine che sono il menu del disco non c'è
  niente da mettere: la prima è il menu principale ([Video e titoli](05-videos-and-titles.md#capitoli)).
* Quando i capitoli cambiano, **Aggiorna il menu dei capitoli** aggiorna i pulsanti creati da BDStyler, aggiunge o
  toglie pagine in fondo e lascia le tue modifiche: decorazioni, testi, sfondi, i pulsanti che hai creato e il menu a
  cui porta **Indietro**. Un pulsante che riproduce un capitolo del titolo, o che porta alla pagina precedente o
  successiva, conta come creato da BDStyler anche se l'hai creato tu, e uno di cui hai cambiato l'etichetta riprende il
  nome del suo capitolo. Ogni pulsante conserva la posizione del suo nome (nel pulsante, oppure a parte: sotto, a
  destra, a sinistra o sopra l'immagine), e un pulsante nuovo prende quella del primo pulsante di capitolo. Il numero
  di colonne e di righe non può cambiare durante un aggiornamento: elimina le pagine e generale di nuovo.
* Se elimini una pagina a mano, **Aggiorna il menu dei capitoli** la ricrea, e i pulsanti che portavano ad essa
  vengono diretti verso le pagine che restano. Un tuo pulsante che portava a una pagina che un aggiornamento
  toglie, dopo non punta più a nulla: dirigilo verso un'altra pagina.
* Se elimini il titolo, le sue pagine restano, con pulsanti che non portano da nessuna parte: eliminale come
  qualsiasi menu. Le pagine che sono il menu del disco, invece, se ne vanno con il loro titolo, e quelle vicine
  vengono collegate tra loro (una pagina a cui hai aggiunto un pulsante che porta altrove resta). Un modello che
  crei da un progetto conserva le sue pagine: quando in ogni slot c'è un video, aggiornale con **Aggiorna il menu
  dei capitoli**.
* Le immagini del video sui pulsanti sono un esperimento (la finestra **Genera** ha una casella per esse). Con esse, il
  suo elenco **Testo dei pulsanti** (dalla 2.10.0) dice dove va il nome di ogni capitolo: **Nel pulsante**, sotto l'immagine, per
  cominciare, oppure **Sotto**, **A destra**, **A sinistra** o **Sopra** l'immagine, su una targhetta a parte
  ([il testo separato dall'immagine](07-buttons.md#il-testo-separato-dallimmagine)). L'immagine e la sua targhetta
  riempiono lo spazio del pulsante: con il nome a destra o a sinistra, l'immagine è più piccola e mantiene le sue
  proporzioni, e il nome va su più righe se necessario; con il nome sotto o sopra, l'immagine mantiene la larghezza del
  pulsante e mostra una larga striscia del video, come nel pulsante. Quando una griglia fitta o un bordo spesso dei
  pulsanti non lasciano spazio per questo (l'immagine si ridurrebbe a una strisciolina, o la targhetta sarebbe troppo
  stretta), i nomi restano nei pulsanti, e la finestra lo dice. Quando ci sono nomi lunghi, i caratteri dei nomi dei
  capitoli si rimpiccioliscono, allo stesso modo su tutte le pagine, perché stiano nelle targhette (sotto e sopra, al
  massimo di un quinto per i tuoi nomi); un nome molto lungo, o un nome lungo con 4 o 5 colonne, può comunque essere tagliato, con «…»,
  a volte più corto su una targhetta che nel pulsante. Un successivo aggiornamento del menu mantiene questa dimensione.
  Un pulsante di una pagina è come gli altri per la **Tavolozza dei colori**, che ne cambia i colori insieme a quelli
  degli altri menu.

## Le proprietà di un menu

Fai clic su una parte vuota del menu (o premi **Esc**): la scheda **Proprietà** del riquadro di destra
mostra il menu stesso, in sezioni: **Menu**, **Sfondo**, **Musica** e **Informazioni**.

* **Nome**: il nome del menu in BDStyler. Lo spettatore non lo vede.
* **Risoluzione**: la dimensione del menu, che è **la dimensione del disco**: 1920 × 1080 su un disco
  normale, 1280 × 720 su un **disco 720p** (un formato sperimentale, riprodotto in parte su un solo lettore, solo a 50 immagini al secondo: vedi
  [Creare il disco](09-making-the-disc.md)). Viene mostrata, non scelta. Un menu dell'altra dimensione (un
  progetto fatto per un altro disco, o con una vecchia versione di BDStyler) lo dice in rosso sotto la
  dimensione, e non si può masterizzare finché non è convertito: premi **Converti al formato del disco**.
  Il menu prende la dimensione del disco, e i suoi elementi, il loro testo, i loro bordi, i contorni e le
  ombre dei loro effetti, e le tue guide vengono spostati e ridimensionati nella stessa proporzione, in
  un solo passo per **Ctrl+Z**. Un menu 1280 × 720 convertito in 1920 × 1080 e di nuovo indietro può
  ritrovarsi con un pixel di scarto qua e là; **Ctrl+Z** è la via di ritorno esatta. Cambiare il formato
  video del disco converte tutti i suoi menu in una volta.
* **Pulsante predefinito**: il pulsante evidenziato quando compare il menu; **(primo pulsante)**
  significa il primo pulsante del menu.
* **Al termine della sua durata** (dalla 2.13.0, sperimentale): ciò che fa il lettore quando il menu è rimasto
  sullo schermo per la sua durata ([Cosa segue un menu](#cosa-segue-un-menu)).
* **Durata del menu** (dalla 2.8.0), solo per un menu con musica, con un video dietro o con qualcosa da fare
  alla fine: quanto dura il suo clip sul disco, o quanto il menu resta sullo schermo
  ([La durata di un menu](#la-durata-di-un-menu)).
* **Sfondo** e **Musica**: vedi sotto.
* **Informazioni**: quanti elementi e quanti pulsanti contiene il menu, il modello del progetto e la
  [verifica Blu-ray](04-the-window.md#il-riquadro-proprietà).

## Lo sfondo

Lo sfondo è nella sezione **Sfondo** delle proprietà del menu (oppure fai clic sulla riga **Sfondo** in
fondo all'[elenco dei livelli](#livelli)), dove **Tipo** offre:

* **Tinta unita**: un solo colore per tutto il menu.
* **Immagine fissa**: un'immagine (PNG, JPEG, BMP, GIF, WebP o TIFF), con un **Adattamento**:
  * **Riempi (ritaglia)**: l'immagine riempie il menu; ciò che sporge dalla forma 16:9 viene tagliato.
  * **Adatta**: l'immagine viene mostrata intera, con il colore di sfondo intorno se la sua forma non è
    16:9.
  * **Allunga**: l'immagine viene stirata fino al menu, deformata se necessario.
* **Video in loop** (dalla 2.8.0): dietro il menu viene riprodotto un video, in continuazione. Anche qui
  c'è un **Adattamento**. Vedi [Un video dietro un menu](#un-video-dietro-un-menu).

Risultato migliore: un'immagine di 1920 × 1080 pixel, o più grande, con la forma 16:9.

### Un video dietro un menu

Scegli **Video in loop** in **Tipo**, poi seleziona il file con il pulsante **…** della riga **Video** (MKV,
MP4, MOV, AVI, M2TS, MTS, TS, M4V, WMV; gli altri file con «Tutti i file»). I pulsanti, i testi e le immagini del
menu restano sopra il video. **Adattamento** dice come il video riempie il menu, come per un'immagine:
**Riempi (ritaglia)**, **Adatta** (intorno si vede il colore di sfondo) o **Allunga**. Un file che BDStyler
non riesce a leggere, o che non contiene nessun video, viene rifiutato, e il menu non cambia.

> [!WARNING]
> **Un video dietro un menu è sperimentale: non è mai stato provato su un lettore.** Provalo prima su un
> disco riscrivibile.

* **L'audio del video non si sente.** Un menu riproduce solo la sua [musica](#la-musica); senza musica, è
  silenzioso.
* Il video viene riprodotto **in loop** finché il menu viene mostrato. Viene ripetuto per riempire la
  [durata del menu](#la-durata-di-un-menu), e tagliato se è più lungo.
* L'editor, le immagini dei menu nel riquadro di sinistra e la [simulazione](08-trying-the-disc.md) mostrano
  solo la **prima immagine** del video.
* Quando si crea il disco, ogni menu con un video ha un clip a sé, ricavato dal video. Ci vogliono alcuni
  minuti per ogni menu, e il clip occupa **spazio sul disco**: al massimo circa 450 MB per un clip di cinque
  minuti su un disco Blu-ray. Sotto i campi, BDStyler dice quanto dura il clip di questo menu e quanto occupa
  al massimo. Una **Durata del menu** più breve dà un clip molto più piccolo.
* Se il file viene spostato, rinominato o eliminato, BDStyler si rifiuta di creare il disco finché non lo
  scegli di nuovo. Finché non è scelto nessun video, viene usato il colore di sfondo.
* Un progetto creato con una versione precedente, che aveva già un video in loop, ora lo mette sul disco.
* Un menu a comparsa non ha sfondo: non ha video.

## La musica

Un menu può riprodurre musica mentre viene mostrato. Nella sezione **Musica** delle proprietà del menu,
**Scegli…** prende un file audio (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Rimuovi** lo
toglie; un menu senza musica è silenzioso.

La musica suona in loop finché il menu viene mostrato. Una musica breve viene ripetuta di seguito fino a
durare almeno cinque minuti, a meno che tu non scelga una [durata del menu](#la-durata-di-un-menu).

Dalla 2.8.0, **Dissolvenza in entrata** e **Dissolvenza in uscita**, mostrate una volta scelta una musica,
fanno salire la musica all'inizio del menu e la fanno scendere alla fine, per una durata da 0 a 60 secondi
(0: nessuna dissolvenza). Ognuna viene applicata **una sola volta per tutto il clip**, non a ogni ripetizione
della musica: la dissolvenza in uscita arriva subito prima che il lettore faccia ripartire il menu. Una
dissolvenza più lunga del clip viene accorciata. Cambiando la musica, le dissolvenze restano.

> [!WARNING]
> **La musica dei menu è sperimentale.** L'hanno riprodotta due lettori. Sul primo, ogni volta che la
> musica ricominciava, lo schermo diventava nero per qualche secondo e l'evidenziazione tornava al primo
> pulsante. La versione 1.0 ha cambiato il modo in cui il disco la gestisce: sul secondo, con un disco
> della versione 1.0, non è successa nessuna delle due cose; il primo non è stato riprovato. Provala prima
> su un disco riscrivibile.

## La durata di un menu

Un menu con musica, o con un video dietro, è un piccolo filmato che il lettore fa ripartire quando finisce:
in quel momento lo schermo può diventare nero per un attimo. Dalla 2.8.0, **Durata del menu**, nella sezione
**Menu**, dice quanto dura il filmato:

* **Automatica (≥ 5 min)**, il valore iniziale: almeno cinque minuti, perché il menu ricominci di rado. La
  musica viene suonata per intero, tutte le volte che occorre; se c'è anche un video, il menu dura almeno
  quanto il video (fino a 10 minuti). Con un video e senza musica, il video viene riprodotto per intero, tutte
  le volte che occorre; uno più lungo di 10 minuti viene tagliato a 10 minuti.
* Un tempo scelto da te, da 5 secondi a 1 ora: la musica e il video vengono ripetuti, o tagliati, per
  riempirlo esattamente.

Una durata breve dà un disco più piccolo e più veloce da creare, ma il menu ricomincia più spesso. Un menu
fisso (senza musica né video) non è un filmato di questo genere: ha questo campo solo quando si sceglie qualcosa
per [la sua fine](#cosa-segue-un-menu). Un menu a comparsa non ce l'ha mai.

## Cosa segue un menu

Dalla 2.13.0, **Al termine della sua durata**, nella sezione **Menu** delle proprietà di un menu, dice che cosa fa
il lettore quando il menu è rimasto sullo schermo per la sua durata:

* **Il menu ricomincia** (un menu con musica o video) o **Il menu resta sullo schermo** (un menu fisso): il
  valore iniziale, ciò che un disco faceva finora;
* **Interrompi la riproduzione**: non viene più riprodotto nulla;
* **Riproduci «…»**: un titolo del disco, per esempio il film, che così parte da solo se nessuno sceglie;
* **Torna al menu principale**, o **Menu «…»**: un altro menu.

**Durata del menu** dice allora dopo quanto tempo. Un menu fisso mostra questo campo una volta scelta una fine:
60 secondi all'inizio, da 5 secondi a 1 ora. Un menu con musica o video conserva la sua durata; con
**Automatica (≥ 5 min)**, la fine arriva solo dopo almeno cinque minuti.

> [!WARNING]
> **Sperimentale: mai provato su un lettore.** Provalo prima su un disco riscrivibile.

* Il tempo si conta da quando il menu compare. Passare da un pulsante all'altro non lo fa ripartire: chi sta
  ancora leggendo il menu ne viene portato via quando è trascorso. Mostrare di nuovo il menu lo fa ripartire.
* Perché la fine non si raggiunga a mano, il disco chiede al lettore di rifiutare il capitolo successivo,
  l'avanzamento veloce e il salto a un istante finché è mostrato un menu così. Un lettore può comunque chiudere
  prima un menu fisso, per esempio con il suo tasto di **Riproduzione**.
* Una fine che riproduce un titolo lo riproduce da solo, anche dopo **Riproduci tutto**. Un pulsante
  [**Riprendi la riproduzione**](07-buttons.md#il-pulsante-riprendi-sperimentale) non sa allora più dove era il
  film. Una fine che mostra un altro menu lo conserva.
* La [simulazione](08-trying-the-disc.md) non conta il tempo: premi **Fine** in un menu per vedere che cosa lo
  segue.

## Aggiungere elementi

I pulsanti del gruppo **Aggiungi** della barra degli strumenti aggiungono:

| Elemento | Che cos'è | Scorciatoia |
|---|---|---|
| **Testo** | una riga o un paragrafo di testo | **T** |
| **Immagine** | un file immagine: un logo, una foto, un disegno con trasparenza (PNG) | |
| **Forma** | una forma colorata: Rettangolo, Ellisse, Triangolo, Rombo, Pentagono, Esagono, Ottagono, Stella, Cuore, Freccia, Gallone, Parallelogramma, Croce, Striscione, Fumetto | |
| **Pulsante** | qualcosa che lo spettatore può confermare: vedi [I pulsanti](07-buttons.md) | **B** |

Il nuovo elemento compare al centro della parte del menu che vedi, selezionato: le sue proprietà sono a
destra. Puoi anche trascinare un'immagine dal tuo gestore di file e rilasciarla sul menu: diventa
un'immagine del menu.

## Selezionare, spostare, ridimensionare

* **Fai clic** su un elemento per selezionarlo. **Ctrl**+clic, o **Maiusc**+clic, aggiunge un elemento alla
  selezione, o lo toglie. **Ctrl+A** seleziona tutto, elementi bloccati compresi; **Esc** non seleziona
  niente.
* **Traccia un rettangolo** partendo da una parte vuota del menu per selezionare tutti gli elementi che
  tocca; con **Ctrl** o **Maiusc** premuto, si aggiungono alla selezione. Il rettangolo può partire anche da
  un elemento [bloccato](#visibile-e-bloccato), come un'immagine di sfondo o la cornice di alcuni modelli,
  e non prende gli elementi bloccati: **Canc** poi non li elimina. L'unica eccezione è l'elemento bloccato
  di un [gruppo](#raggruppare) che ha anche elementi non bloccati: viene con il suo gruppo quando il
  rettangolo tocca uno di questi, e nessun rettangolo parte da lui.
* **Trascina** un elemento selezionato per spostarlo. I **tasti freccia** lo spostano di un pixel,
  **Maiusc**+frecce di dieci.
* **Trascina una maniglia** (i quadratini intorno alla selezione) per ridimensionarlo. Con più elementi
  selezionati, vedi [Ridimensionare più elementi insieme](#ridimensionare-più-elementi-insieme).
* **Canc** elimina la selezione.
* **Fai doppio clic** su un elemento per andare al suo campo principale nella scheda **Proprietà** (il
  testo di un testo, l'etichetta di un pulsante). Su un elemento di un [gruppo](#raggruppare), lo estrae
  anche dal suo gruppo.

### Posizioni esatte

La sezione **Posizione** della scheda **Proprietà** dà la posizione (**X**, **Y**: l'angolo in alto a
sinistra, in pixel, a partire dall'angolo in alto a sinistra del menu) e la dimensione (**↔** larghezza,
**↕** altezza) dell'elemento. Digita i numeri per una composizione esatta. Il menu misura 1920 × 1080
pixel (1280 × 720 su un disco 720p: la dimensione del menu è la dimensione del disco). La sezione qui
sopra, che porta il nome del tipo di elemento (**Testo**, **Immagine**, **Forma** o **Pulsante**),
contiene il suo **Nome**, che serve solo a te.

### Ridimensionare più elementi insieme

Dalla 2.8.0, quando sono selezionati due o più elementi non bloccati (o un gruppo), li circonda una cornice
tratteggiata con otto maniglie. Trascina una maniglia per ridimensionarli tutti insieme: mantengono la loro
disposizione reciproca.

* Trascinando un **angolo** si mantengono le proporzioni finché **Mantieni le proporzioni** (qui sotto) è
  spuntata, come all'inizio; tenendo premuto **Maiusc** si ottiene l'opposto. Trascinando un **lato** si
  stira in una sola direzione.
* L'angolo o il lato opposto resta dov'è, e i bordi [si agganciano](#griglia-magnetismo-e-zone-di-sicurezza).
  Un elemento che era dentro il menu resta dentro il menu, e un lato più lungo di 16 pixel non scende mai
  sotto i 16 pixel.
* Una forma ruotata di un angolo diverso da un quarto di giro fa mantenere le proporzioni a tutta la
  selezione. Un elemento bloccato resta com'è; un elemento nascosto di un gruppo ridimensionato per intero
  segue il suo gruppo.
* Un pulsante video il cui testo è
  [separato dall'immagine](07-buttons.md#il-testo-separato-dallimmagine) viene ridimensionato insieme al suo
  testo.
* Un solo **Ctrl+Z** annulla tutto il ridimensionamento.

Nella scheda **Proprietà**, con più elementi selezionati, **Area della selezione** dà il riquadro che li
contiene tutti: **X**, **Y**, **↔** (larghezza) e **↕** (altezza). Digita **X** o **Y** per spostare gli
elementi insieme, **↔** o **↕** per ridimensionarli a partire dall'angolo in alto a sinistra. Due caselle
decidono come, per i campi e per le maniglie:

* **Mantieni le proporzioni**, spuntata all'inizio: la larghezza e l'altezza cambiano insieme.
* **Ridimensiona anche i testi**, non spuntata all'inizio: vengono ridimensionati anche le lettere, i bordi,
  gli angoli arrotondati, i contorni e le ombre, secondo il minore dei due fattori. Se non è spuntata,
  mantengono la loro dimensione.

Le due caselle non vengono ricordate dopo la chiusura della finestra.

### Lo stile di più elementi insieme

Dalla 2.10.0, con più elementi selezionati, la scheda **Stile** li regola insieme. Ha le sezioni di ogni tipo di elemento
della selezione: **Carattere** per i testi e i pulsanti, **Aspetto (3 stati)** per i pulsanti, **Contorno** per
i testi e i pulsanti, **Riempimento e contorno** e **Sfumatura** per le forme, **Ombra** per i testi, le forme e
i pulsanti, **Opacità** per le immagini. Su un pulsante, **Contorno** e **Ombra** sono quelli
[della sua etichetta](07-buttons.md#il-contorno-e-lombra-delletichetta). Una sezione che riguarda solo dei
pulsanti si chiama **Contorno del testo** o **Ombra del testo**. Quando qualcosa riguarda solo una parte degli
elementi, una riga **Si applica a:** dice quali.

* Dove gli elementi sono diversi, un campo mostra **(vari)**, un colore mostra i loro affiancati e una casella è
  spuntata a metà. Niente cambia finché non cambi tu un campo.
* Il valore che dai va a tutti gli elementi che hanno quell'impostazione, anche quelli bloccati; un
  solo **Ctrl+Z** lo annulla.
* In un campo numerico con **(vari)**, le frecce aumentano o diminuiscono ogni elemento a partire dal suo
  numero, e un numero che digiti viene dato a tutti.
* L'immagine scelta per un pulsante viene data a tutti i pulsanti selezionati; **×** la toglie a tutti.

### Visibile e bloccato

* **Visibile**: deselezionalo per nascondere un elemento. Un elemento nascosto non viene mostrato
  nell'editor né masterizzato. Utile per provare una variante senza cancellare niente. Un elemento
  nascosto non si può più selezionare sul menu: per mostrarlo di nuovo, fai clic sul suo occhio
  nell'[elenco dei livelli](#livelli).
* **Bloccato**: un elemento bloccato non si può spostare né ridimensionare per errore, per esempio
  un'immagine di sfondo.

L'occhio e il lucchetto dell'[elenco dei livelli](#livelli) fanno lo stesso, senza selezionare
l'elemento.

## Disporre

### Allineare e distribuire

**Allinea**, nella barra degli strumenti (o nel menu che si apre con il clic destro), apre l'elenco:

* **Allinea a sinistra**, **Centra orizzontalmente**, **Allinea a destra**;
* **Allinea in alto**, **Centra verticalmente**, **Allinea in basso**;
* **Distribuisci orizzontalmente**, **Distribuisci verticalmente**: spazi uguali tra tre o più elementi;
  i due elementi alle estremità non si muovono.

Gli allineamenti si applicano a tutta la selezione. Un elemento da solo si allinea al menu: **Centra
orizzontalmente** lo mette al centro dello schermo.

### Impilare

Gli elementi stanno uno sopra l'altro, l'ultimo aggiunto in cima. Per cambiarlo, usa i pulsanti **Primo
piano**, **Secondo piano**, **Avanti** e **Indietro** della barra degli strumenti, oppure il menu che si
apre con il clic destro, che ne riporta i nomi completi:

| Comando | Scorciatoia |
|---|---|
| **Porta in primo piano** | **Ctrl+Maiusc+]** |
| **Porta avanti** (di un livello) | **Ctrl+]** |
| **Porta indietro** (di un livello) | **Ctrl+[** |
| **Porta in secondo piano** | **Ctrl+Maiusc+[** |

Puoi anche trascinare una riga dell'[elenco dei livelli](#livelli) nel punto della pila in cui la vuoi.

### Raggruppare

Seleziona due o più elementi e premi **Ctrl+G** (il pulsante **Raggruppa** della barra degli strumenti,
oppure clic destro) per farne un **gruppo**. Gli elementi di un gruppo vengono trattati come uno solo:

* un clic su uno di essi, o un rettangolo di selezione che ne tocca uno non bloccato, seleziona tutto il
  gruppo, elementi bloccati compresi; **Ctrl**+clic (o **Maiusc**+clic) su uno di essi aggiunge tutto il
  gruppo alla selezione, o lo toglie;
* un trascinamento o i tasti freccia spostano il gruppo come un blocco;
* i comandi di impilamento (**Porta in primo piano**…) spostano tutto il gruppo e tengono i suoi elementi
  vicini: in un gruppo non si infila mai un altro elemento in mezzo;
* **Duplica** e **Incolla** di un gruppo intero fanno un nuovo gruppo a sé; la copia di un solo elemento
  di un gruppo non entra in nessun gruppo.

Per lavorare su un elemento di un gruppo senza uscirne, **fai doppio clic** su di esso: l'elemento viene
estratto dalla selezione, e lo spostamento, il ridimensionamento o le proprietà valgono per lui solo,
finché non selezioni qualcos'altro (il gruppo torna allora a essere uno). Raggruppare di nuovo elementi
che appartengono già a dei gruppi li riunisce in un solo gruppo.

**Ctrl+Maiusc+G** (**Separa**) scioglie i gruppi della selezione: gli elementi restano dove sono,
selezionati. Entrambi i comandi sono un solo passo di **Annulla**.

Un elemento **nascosto** di un gruppo segue il gruppo quando il gruppo viene spostato per intero, così che
mostrandolo di nuovo lo si ritrovi al suo posto; resta dov'è quando si sposta o si ridimensiona un solo
elemento. Un elemento **bloccato** resta dov'è quando il gruppo si sposta, e gli altri si muovono attorno
a lui: per spostare un gruppo che contiene un elemento bloccato, afferra un altro dei suoi elementi
(afferrare quello bloccato non sposta nulla).

I gruppi vengono salvati nel file del progetto e non fanno nulla sul disco: non vengono masterizzati.

### Griglia, magnetismo e zone di sicurezza

Con il pulsante **Visualizza**, in basso nella finestra:

* **Griglia** (**Ctrl+'**) disegna una griglia sul menu, per allineare a occhio. Quando riduci lo zoom
  al punto che le sue linee sarebbero più vicine di 6 pixel dello schermo, non vengono disegnate, ma la
  griglia funziona ancora.
* **Passo della griglia** è la distanza tra due linee della griglia, e il passo del magnetismo: **5**,
  **10** (il valore iniziale), **20** o **40** pixel del menu. Vale per tutti i menu aperti e viene
  ricordato per i successivi e per le sessioni future (è una preferenza, non fa parte del progetto).
* **Magnetismo**: mentre sposti o ridimensioni un elemento, viene attirato da ciò che c'è sul menu, e
  dalla griglia dove non c'è nulla di vicino (qui sotto).
* **Zone di sicurezza**: due cornici. Alcuni televisori tagliano i bordi dell'immagine: tieni i pulsanti
  dentro la cornice esterna (il 93 % dello schermo, la zona «azione») e i testi dentro quella interna (il
  90 %, la zona «titolo»).

**Che cosa attira un elemento.** Quando l'elemento che sposti arriva a meno di **6 pixel dello schermo** da
una linea, vi salta sopra, e una **linea rosa** attraverso il menu mostra su che cosa si trova, finché non
rilasci il mouse. Sono 6 pixel dello schermo, non del menu: la sensazione è la stessa a ogni zoom (al 50 %
sono 12 pixel del menu, al 200 % sono 3). Le linee sono:

* il **bordo sinistro, il centro e il bordo destro** degli altri elementi, e il loro bordo superiore,
  centro e bordo inferiore (un bordo sinistro va su un bordo destro come su un altro bordo sinistro);
* le stesse linee della **cornice del menu**: i suoi bordi e le sue due linee centrali;
* le **zone di sicurezza**, solo finché sono mostrate;
* le **guide** del menu, solo finché i [righelli](#righelli-e-guide) sono mostrati.

Ogni direzione fa per conto suo: un elemento può incontrare una linea in orizzontale e nessuna in
verticale. Dove più linee sono a portata, vince la più vicina. Dove non ce n'è nessuna, l'elemento si ferma
sulla **griglia**. Un elemento **bloccato** attira gli altri (è sullo schermo e un buon riferimento); uno
**nascosto** no. L'elemento che sposti, o quelli che sposti con lui, non attirano mai se stessi. Un
elemento resta sempre dentro la cornice.

Quando **ridimensioni**, il bordo che tiri viene attirato allo stesso modo (dalle linee trasversali, o
longitudinali, che può raggiungere) e mostra la sua linea rosa; gli altri bordi restano dove sono.

**Più elementi insieme.** Una selezione, o un gruppo, si sposta come **un solo riquadro**: il riquadro che
contiene tutti gli elementi è ciò che si aggancia (a una linea, o alla griglia) e che viene tenuto dentro
la cornice, e ogni elemento si sposta della stessa distanza. Quando quel riquadro è più grande del menu
(una forma può uscire dal menu), viene messo contro il bordo superiore o sinistro del menu, ma non oltre
quanto permettono le verifiche: un elemento che accettano quando premi il mouse non viene rifiutato dopo
il trascinamento. Gli elementi mantengono la loro disposizione reciproca, anche se non sono sulla griglia.
Un elemento **bloccato** della selezione resta dov'è e non fa parte del riquadro.

**Magnetismo** disattivato spegne tutto: niente linee, niente griglia, l'elemento va dove si trova il mouse
(non può comunque uscire dalla cornice). I tasti freccia non cambiano.

Niente di tutto questo viene masterizzato: ti aiutano solo nell'editor.

### Righelli e guide

**Visualizza › Righelli e guide** (**Ctrl+R**) mostra un **righello** lungo il bordo superiore e uno lungo
il bordo sinistro del menu. Sono graduati in pixel del menu, con un numero ogni tanto a seconda dello zoom
(ogni 100 pixel al 50 %, ogni 50 al 100 %…), e un segno su ciascuno segue il mouse. La parte più chiara di
un righello è il menu. I righelli valgono per tutti i menu aperti, anche per quelli che aprirai dopo; non
vengono ricordati per la sessione successiva (partono nascosti) e scompaiono durante la **simulazione**,
che esegue il menu, e tornano con essa.

Una **guida** è una linea attraverso tutto il menu che posi a mano per allineare le cose: è disegnata in
ciano sopra il menu e attira gli elementi che sposti (vedi [sopra](#griglia-magnetismo-e-zone-di-sicurezza)).
Ce ne sono di due tipi, **orizzontali** e **verticali**, quante ne vuoi in ogni menu.

* **Creare una guida**: premi il mouse su un righello e trascina fuori da esso. Una guida orizzontale esce
  dal righello superiore, una verticale da quello sinistro. Mentre trascini, la guida segue il mouse e la
  sua posizione, in pixel del menu, è scritta accanto. Rilascia il mouse sul menu per crearla. **Esc**
  rinuncia. Una guida rilasciata di nuovo sul righello, o oltre il menu, non viene creata.
* **Dove si ferma**: sulla **griglia** finché il magnetismo è attivo (al passo della griglia), sul pixel
  sotto il mouse quando il magnetismo è disattivato. Due guide della stessa direzione non sono mai nello
  stesso punto.
* **Spostare una guida**: premi il mouse su di essa, entro 3 pixel dello schermo (lo stesso a ogni zoom), e
  trascina; il puntatore mostra che la tieni. Segue la griglia allo stesso modo. Una guida ha la
  precedenza sugli elementi che attraversa: premerla non li seleziona né li sposta. L'eccezione è la
  **maniglia di ridimensionamento** di un elemento selezionato: tiene il mouse, così che una guida lungo
  il bordo di un elemento non gli tolga le maniglie.
* **Togliere una guida**: trascinala di nuovo su un righello, o fuori dal menu, e rilascia.
* **Cancella guide** (**Visualizza › Cancella guide**) toglie tutte le guide del menu in cui ti trovi. È
  disattivato quando quel menu non ha guide e durante la simulazione.

Ogni guida creata, spostata, tolta o cancellata è un passo di **Annulla** a sé. Finché i righelli sono
nascosti, le guide non vengono né disegnate né gestite e non attirano nulla; mostrare di nuovo i righelli
le restituisce. Una guida che si trova fuori dalla cornice del menu (dopo un cambio di risoluzione) viene
conservata, ma non viene disegnata e non attira nulla.

Le guide appartengono al loro menu: vengono salvate nel file del progetto, copiate con un menu e
ripristinate da **Annulla**. Non fanno nulla sul disco: non vengono masterizzate. L'[editor
Android](../../advanced-guide/11-android.md) le conserva nel progetto, senza mostrarle né modificarle.

## Livelli

L'**elenco dei livelli** mostra gli elementi del menu aperto in un unico elenco, quello davanti in alto:
si legge come la pila degli elementi sul menu, dal davanti al fondo. Sta nel riquadro di sinistra, sotto i
menu e i titoli; mostralo o nascondilo con **Visualizza › Riquadro dei livelli**. Segue il menu mostrato
nell'editor.

Ogni riga ha il simbolo del tipo di elemento (pulsante, testo, immagine o forma), il suo nome, un
**occhio** e un **lucchetto**. Un elemento che non ha un nome suo viene chiamato con ciò che mostra:
l'etichetta di un pulsante, la prima riga di un testo, il file di un'immagine, la forma di una forma. Il
pulsante a forma di imbuto sopra l'elenco tiene solo le righe il cui nome o tipo contiene ciò che digiti
(**Esc** chiude il campo). L'ultima riga, **Sfondo**, apre le [impostazioni dello sfondo](#lo-sfondo).

* **Selezionare**: fai clic su una riga per selezionare l'elemento sul menu; **Ctrl**+clic aggiunge una
  riga alla selezione o la toglie, **Maiusc**+clic seleziona le righe tra due clic. Anche la selezione del
  menu viene mostrata nell'elenco, così i due concordano, anche dopo **Raggruppa**, **Separa** o
  **Annulla**. L'unica riga che si può selezionare senza che il menu la segua è quella di un elemento
  nascosto (il menu non può selezionarlo): resta evidenziata finché non viene mostrato di nuovo, poi
  l'evidenziazione sparisce, perché sul menu non è selezionato nulla.
* **Occhio**: fai clic per nascondere l'elemento o mostrarlo di nuovo. Un elemento nascosto è attenuato
  nell'elenco, e l'elenco è la via per tornare a lui, dato che un elemento nascosto non si può selezionare
  sul menu. Passando sull'occhio si legge che cosa farà il clic.
* **Lucchetto**: fai clic per bloccare l'elemento o sbloccarlo, come con **Bloccato** nelle proprietà.
* **Rinominare**: fai doppio clic su un nome, oppure seleziona la riga e premi **F2**; digita il nuovo nome
  e premi **Invio** (**Esc** rinuncia). Lasciare il nome vuoto restituisce all'elemento il nome che mostra
  da sé. Il nome è solo per te: non viene masterizzato.
* **Riordinare**: trascina una riga tra altre due; una linea mostra dove andrà a finire. Seleziona prima
  più righe per spostarle insieme; mantengono il loro ordine. Rilasciato in fondo, un elemento va sul
  fondo.
* **Duplicare ed eliminare**: i due pulsanti nell'intestazione dell'elenco, prima dell'imbuto, duplicano o
  eliminano gli elementi selezionati, come **Ctrl+D** e **Canc** sul menu. Un clic destro sull'elenco apre
  i comandi del menu: taglia, copia, incolla, duplica, elimina, seleziona tutto, allinea, raggruppa,
  separa, la posizione nella pila, nascondi o mostra, e blocca o sblocca. Anche così si mostra di nuovo un
  elemento nascosto: seleziona prima la sua riga.

Ogni modifica fatta nell'elenco è un passo di **Annulla** a sé, come la stessa modifica fatta sul menu.

Un [gruppo](#raggruppare) è una riga con i suoi elementi sotto (aprila o chiudila con la freccia).
L'occhio e il lucchetto della riga del gruppo valgono per tutti gli elementi del gruppo; quando gli
elementi differiscono, mostrano mezzo simbolo, e un clic li nasconde o li blocca allora tutti. Una riga di
gruppo viene selezionata sul menu per intero e non si può rinominare. Nell'elenco gli elementi si muovono
tra loro e gli elementi di un gruppo restano nel gruppo: rilasciare un elemento tra quelli di un gruppo, o
un elemento di un gruppo fuori da esso, viene rifiutato (la linea non compare). **Raggruppa** e **Separa**
sono i modi per cambiare chi sta in un gruppo.

L'elenco non è disponibile (è disattivato) durante la simulazione. I livelli sono solo un aiuto
dell'editor: ciò che viene masterizzato è il menu come lo dà l'elenco.

## Copiare, incollare, duplicare

* **Ctrl+C**, **Ctrl+X** e **Ctrl+V** copiano, tagliano e incollano elementi, all'interno di un menu, da
  un menu all'altro, e persino tra due progetti aperti in due finestre di BDStyler.
* **Ctrl+D** duplica la selezione, leggermente spostata. Un [gruppo](#raggruppare) duplicato o incollato è
  un nuovo gruppo, separato dall'originale.
* Tutto si può annullare con **Ctrl+Z**, quante volte vuoi, e ripetere con **Ctrl+Y**.

## I testi

Un testo ha il suo **Contenuto** nella scheda **Proprietà** e il suo aspetto nella scheda **Stile**:

* **Contenuto**: il testo stesso; **Invio** inizia una nuova riga, e **Tab** passa al campo successivo
  invece di scrivere una tabulazione.
* **Carattere**, **Dimensione**, **Grassetto**, **Corsivo**.
* **Colore**: fai clic sul campione per scegliere un colore, con la sua opacità.
* **Allineamento**: **Sinistra**, **Centrato** o **Destra**, all'interno della cornice del testo. Il testo
  inizia in cima alla sua cornice.
* **Contorno** e **Spessore del contorno**: una linea del colore scelto intorno a ogni lettera, da 0 a 50
  pixel; a 0 non c'è contorno. Un contorno scuro mantiene leggibile un testo chiaro su qualsiasi foto.
* **Ombra**: selezionala per mettere un'[ombra](#le-ombre) sotto il testo.

I caratteri sono quelli del tuo computer. Il menu viene disegnato come immagini durante la creazione del
disco, quindi il lettore non ha bisogno di alcun carattere; ma un progetto aperto su un altro computer che
non ha il carattere ne mostra un altro.

## Le immagini

**File** e **Adattamento** sono nella scheda **Proprietà**, **Opacità** nella scheda **Stile**:

* **File**: l'immagine, con il pulsante **…** per sfogliare. Le immagini con trasparenza (PNG) la
  mantengono.
* **Adattamento**: **Riempi (ritaglia)**, **Adatta** o **Allunga**, come per lo sfondo.
* **Opacità**: da 0 a 100 %. Al 100 % l'immagine è mostrata così com'è; al di sotto, ciò che le sta sotto
  si vede attraverso, per una filigrana o una foto che non deve attirare lo sguardo; allo 0 % non viene
  disegnata affatto.

## Le forme

**Tipo** e **Rotazione** sono nella scheda **Proprietà**, il resto nella scheda **Stile**:

* **Tipo**: una delle quindici forme.
* **Rotazione**: qualsiasi angolo da 0 a 359 gradi, in senso orario, per puntare una freccia in un'altra
  direzione o inclinare una stella. Vedi [Ruotare una forma](#ruotare-una-forma).
* **Riempimento**: il colore dell'interno, con la sua opacità: un rettangolo scuro semitrasparente dietro
  un testo lo rende leggibile su qualsiasi foto.
* **Contorno** e **Spessore**: il bordo.
* **Raggio degli angoli**: angoli arrotondati, per rettangoli e fumetti.
* **Sfumatura**: selezionala perché l'interno della forma vada dal colore di **Riempimento** al **Colore
  finale**, opacità compresa (una sfumatura verso un colore trasparente svanisce). **Angolo della
  sfumatura** ne dà la direzione, da 0 a 359 gradi: a 0° va da sinistra a destra, a 90° dall'alto in
  basso, a 180° da destra a sinistra. La sfumatura ruota con la forma, e il bordo mantiene il proprio
  colore.
* **Ombra**: selezionala per mettere un'[ombra](#le-ombre) sotto la forma.

### Ruotare una forma

Una forma ruota intorno al centro del suo riquadro, il rettangolo dato da **X**, **Y**, **Larghezza** e
**Altezza**. Il riquadro in sé non ruota, quindi una forma ruotata può uscirne; ciò che esce dal menu
viene tagliato sul disco, anche se l'editor lo mostra intorno al menu. La cornice e le maniglie della
selezione ruotano con la forma: trascina una maniglia per ridimensionare la forma lungo i suoi stessi
lati.

Un **quarto di giro** (90 o 270 gradi) è trattato secondo il riquadro che la forma allora riempie, un
riquadro largo diventato alto: è quel riquadro che **X**, **Y**, **Larghezza** e **Altezza** allora
mostrano, che resta dentro il menu (contro il suo bordo superiore o sinistro quando è più grande del
menu), che si aggancia, e su cui si regolano i comandi di **Allinea**. A qualsiasi altro angolo tutto
questo si regola sul riquadro della forma prima che ruoti, e un ridimensionamento non viene attirato
dalle linee del menu.

A un angolo simile, una forma lunga non sempre può essere portata contro un bordo del menu: un rettangolo
lungo e sottile ruotato di 80 gradi si ferma molto prima dei bordi sinistro e destro, perché il riquadro
che resta dentro il menu è quello di prima della rotazione. Per la stessa ragione, quando quel riquadro
tocca un bordo del menu, alcune maniglie non ingrandiscono la forma, nemmeno sul lato opposto: allontana
prima la forma dal bordo. Cambiare l'angolo non sposta mai una forma: se allora esce dal menu, lì viene
tagliata, e il disco si può creare lo stesso.

I rettangoli e le ellissi ruotano come le altre forme. In un progetto creato con una versione precedente
di BDStyler, le forme hanno l'aspetto che avevano: quella che era ruotata di un quarto di giro è
nello stesso posto, e un rettangolo o un'ellisse, che allora non ruotavano, ha di nuovo la rotazione a 0.

## Le ombre

Un testo, una forma o l'etichetta di un pulsante può proiettare un'ombra: la propria sagoma in un solo colore,
spostata e sfocata, disegnata sotto. Seleziona **Ombra** nelle sue proprietà, poi regola:

* **Colore dell'ombra**: il colore dell'ombra, con la sua opacità. All'inizio un'ombra è nera, al 60 %.
* **Scostamento X** e **Scostamento Y**: di quanto l'ombra è spostata verso destra e verso il basso, da
  −200 a 200 pixel. Un numero negativo la sposta verso sinistra o verso l'alto; 0 e 0 la lasciano proprio
  sotto l'elemento, dove una sfocatura ne fa un alone.
* **Sfocatura**: su quanti pixel il bordo dell'ombra sfuma, da 0 a 50; a 0 il bordo è netto.

L'ombra di un testo o di un'etichetta segue le sue lettere, con il loro contorno se ne hanno uno; l'ombra di
una forma segue la forma così com'è ruotata, bordo compreso. Un'ombra si vede attraverso un elemento che non è
opaco.

L'ombra e il contorno di un testo o di una forma sono disegnati intorno al loro elemento: possono uscire dalla
sua cornice, e dal menu, dove vengono tagliati. Non contano quando l'elemento viene spostato, agganciato o
allineato, e un clic su di essi non lo seleziona. Come il resto del menu, fanno parte della sua immagine di
sfondo, a colori pieni. Quelli dell'[etichetta di un pulsante](07-buttons.md#il-contorno-e-lombra-delletichetta)
fanno invece parte delle immagini del pulsante: vengono tagliati ai suoi bordi e condividono i colori dei
pulsanti ([Menus in depth](../../advanced-guide/04-menus-in-depth.md), in inglese).

## Il menu a comparsa di un titolo

Un titolo può avere un menu tutto suo che si apre sopra il film: il suo **menu a comparsa**, una funzione
sperimentale.

![Il menu a comparsa del titolo «Giorno 1» nell'editor: una barra scura con una riga per l'audio, una per i sottotitoli, una per i capitoli e una per gli altri video, sopra lo schermo grigio che sta al posto del film](../../images/it/popup-menu.webp)

I suoi comandi sono sul titolo, non nell'elenco dei menu:
[Video e titoli](05-videos-and-titles.md#menu-a-comparsa) dice come crearlo, aprirlo e rimuoverlo. Una volta
aperto nell'editor, i suoi testi, immagini, forme, pulsanti, livelli e guide sono quelli di qualsiasi menu, e
così pure **Ctrl+Z**. Ecco che cosa cambia:

* **Il film è dietro.** L'editor mostra al suo posto uno schermo grigio scuro, che non viene mai
  masterizzato. Il menu non ha né sfondo né musica: le sue proprietà non li offrono. Lascia libera la maggior
  parte dell'immagine, e metti i testi e i pulsanti sopra una forma, come la barra scura del menu già pronto:
  si devono leggere sopra una scena chiara come sopra una scura. La barra e i nomi delle righe di quel menu
  sono [bloccati](#visibile-e-bloccato): sbloccali per spostarli.
* **Non gli si dà un nome.** BDStyler lo chiama **Menu a comparsa di «Film»**, dal suo titolo, la cui riga è
  quella selezionata nel riquadro di sinistra finché il menu è nell'editor. Non può essere il menu
  principale, e nessun pulsante può portarci: lo apre solo il tasto del telecomando.
* **I suoi pulsanti non possono sovrapporsi.** Il formato dei dischi lo vieta, e le verifiche rifiutano il
  disco finché non vengono allontanati. Lascia **8 pixel o più** tra due pulsanti, oppure niente: dove quasi
  si toccano, il disco non può mostrare ciò che è disegnato tra loro (la barra, per esempio), e le verifiche
  ti avvisano.
* **Divide 254 colori** tra i suoi pulsanti, i suoi testi, le sue forme e le sue immagini, mentre lo sfondo
  di un menu normale conserva tutti i suoi. Le tinte unite e i testi non ne risentono; una foto, una
  sfumatura o un'ombra larga possono mostrare dei gradini.
* **Può contenere un centinaio di pulsanti**, tutti sullo schermo insieme. Il menu già pronto resta entro ciò che
  il formato permette; un menu tuo che non lo fa viene rifiutato all'inizio della compilazione, con
  l'indicazione di che cosa fare.

## I colori di tutto il progetto

**Tavolozza dei colori…**, nella scheda **Stile** quando non c'è niente di selezionato (fai clic su una
parte vuota del menu), elenca ogni colore usato dai menu, ciascuno con ciò che dipinge, e un'anteprima di
un menu. La apre anche la [ricerca dei comandi](04-the-window.md#la-barra-del-titolo), digitando
«tavolozza».

![La tavolozza dei colori di una serie: le tre combinazioni di colori del suo modello, ogni colore dei menu con ciò che dipinge, e il menu principale con quei colori](../../images/it/color-palette.webp)

* Fai clic su un colore per cambiarlo: cambia **ovunque** venga usato, in ogni menu, e ogni elemento
  mantiene la sua opacità.
* In un progetto creato da un modello vengono offerte anche le **Combinazioni di colori** del modello: un
  clic ridipinge tutti i menu con un'altra combinazione. Un elemento che hai dipinto tu di un altro colore
  lo mantiene. Un [menu a comparsa](#il-menu-a-comparsa-di-un-titolo) resta scuro: solo i suoi pulsanti
  selezionati seguono la combinazione.
* Il colore di un contorno, di un'ombra o della fine di una sfumatura è uno dei colori dei menu solo
  finché quell'effetto è attivo. Disattivato (un contorno di 0 pixel, **Ombra** o **Sfumatura**
  deselezionata), non è elencato, e né un cambio di colore né una combinazione di colori lo toccano.

Tutta la modifica si annulla con un solo **Ctrl+Z**.

## Dare al tuo progetto i menu di un modello

Un progetto già fatto può prendere i menu di un modello (di BDStyler o tuo) senza ricominciare da capo: i
suoi video restano, con nomi, tracce, capitoli e impostazioni.

1. Con il progetto aperto, fai clic su **File**, poi su **Nuovo**.
2. Scegli un modello e una delle sue combinazioni di colori, poi fai clic su **Applica al progetto aperto**
   (accanto a **Crea il progetto**).
3. Una finestra mostra quale video occupa quale slot del modello, nell'ordine del progetto; **Sposta su** e
   **Sposta giù** lo cambiano. Dice anche che cosa fa la modifica: quali menu vengono sostituiti, per quali
   video il modello non ha uno slot e che cosa succede ai menu dei capitoli.
4. Fai clic su **Applica**. **Ctrl+Z** restituisce il progetto di prima.

* **Tutti i menu del disco vengono sostituiti** da quelli del modello, con immagini e testi. Restano il nome
  del progetto e le impostazioni del disco.
* Il **titolo** scritto nel menu principale e la sua **musica** vengono mantenuti, anche se il modello ha i
  suoi, se non togli la spunta alle loro caselle. Un titolo troppo lungo per quello del modello viene scritto
  con caratteri più piccoli, e la finestra lo segnala se risultasse comunque tagliato. Un titolo che
  mostra il nome di un video non viene ripreso.
* Anche ciò che il **menu principale** fa [alla fine](#cosa-segue-un-menu), e dopo quanto, viene mantenuto. Le
  fini degli altri menu se ne vanno con loro, e la finestra dice quali.
* Uno **slot senza video** viene rimosso con i suoi pulsanti, se non togli la spunta a **Rimuovi gli slot
  senza video**. Un **video senza slot** resta sul disco, senza pulsante nei menu (tranne per un pulsante
  **Riproduci tutto**, che riproduce anche quello).
* Un [menu dei capitoli generato da BDStyler](05-videos-and-titles.md#capitoli) viene rifatto nello stile
  del modello quando questo ha un menu dei capitoli per quel video; altrimenti viene rimosso, e la finestra
  lo dice: **Genera il menu dei capitoli** lo ricrea.
* Un **video senza capitoli** ne riceve alcuni, distribuiti lungo la sua durata, se i menu del modello hanno
  pulsanti dei capitoli per lui; la finestra lo segnala.
* I [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa) che hai ritoccato restano (un pulsante che
  mostrava un menu scomparso mostra il menu con lo stesso nome, altrimenti il menu principale); quelli già
  pronti vengono rifatti nei colori dei nuovi menu, con il contorno e l'ombra che avevano i loro pulsanti.
  Un video che non ne aveva ne riceve uno già pronto se il modello li ha (**Rimuovi il menu a comparsa** lo
  toglie).

## Salvare i tuoi menu come modello

**File › Salva come modello** salva i menu del progetto, con le loro immagini e la loro musica, come un
tuo modello. Viene poi offerto nelle pagine **Home** e **Nuovo**, accanto ai modelli di BDStyler. Nella
finestra che ne chiede il nome, una casella di **Immagini e musica** tiene un file **collegato** invece di
copiarlo soltanto: ogni nuovo progetto legge allora quel file così com'è (una miniatura rifatta per ogni
disco, per esempio). Un [video dietro un menu](#un-video-dietro-un-menu) non viene conservato: nel modello, al
suo posto resta il colore di sfondo del menu. I menu a comparsa dei titoli restano fuori: i loro pulsanti sono
le tracce e i capitoli dei tuoi video. Una
[presentazione di foto](05-videos-and-titles.md#presentazioni-di-foto-sperimentale) diventa uno slot vuoto,
come un video qualsiasi. Per un modello con più titoli dei video che hai,
[aggiungi degli slot vuoti](05-videos-and-titles.md#aggiungere-uno-slot-vuoto). Vedi
[Templates](../../advanced-guide/05-templates.md) (in inglese) per dare un modello a qualcun altro.

Avanti: [I pulsanti](07-buttons.md).
