# 7. I pulsanti

Un pulsante è ciò che rende interattivo un menu: lo spettatore lo evidenzia con le frecce del telecomando
e lo conferma con **OK**. Ogni pulsante ha un **aspetto** (in tre stati), una o più **azioni** e dei
**vicini** (il pulsante a cui porta ogni freccia).

Aggiungine uno con **Pulsante**, nella barra degli strumenti (o **B**). Le sue proprietà riempiono il
riquadro di destra: l'etichetta e le azioni nella scheda **Proprietà**, l'aspetto nella scheda **Stile**,
le frecce nella scheda **Navigazione**.

## L'etichetta e il carattere

* **Etichetta** (scheda **Proprietà**): il testo scritto sul pulsante, come «Riproduci» o «Capitolo 3».
* **Carattere**, **Dimensione**, **Grassetto**, **Corsivo** (scheda **Stile**): come per un testo.

## L'aspetto, in tre stati

Un pulsante viene disegnato tre volte, perché lo spettatore deve vedere dov'è l'evidenziazione:

* **Normale**: il pulsante quando non è evidenziato;
* **Selezionato**: il pulsante evidenziato dalle frecce;
* **Attivato**: il pulsante nel momento in cui si preme **OK**, prima che avvenga la sua azione.

La sezione **Aspetto (3 stati)** della scheda **Stile** ha una scheda per ogni stato, con:

* **Sfondo**: il colore dell'interno del pulsante (completamente trasparente per un pulsante fatto solo
  di testo);
* **Bordo** e **Spessore**: la cornice che lo circonda;
* **Testo**: il colore dell'etichetta.

**Raggio degli angoli** arrotonda gli angoli, per i tre stati. Per vedere tutti i pulsanti del menu in
uno stato, usa **Visualizza**, in basso nella finestra: **Stato normale**, **Stato selezionato** o **Stato
attivato**.

> [!TIP]
> Fai in modo che lo stato **Selezionato** si distingua chiaramente: un altro colore di sfondo, o un bordo
> spesso. Su un televisore visto dal divano, un cambiamento sottile passa inosservato.

## Che cosa fa un pulsante: le sue azioni

La sezione **Azioni alla conferma** della scheda **Proprietà** elenca ciò che succede quando lo spettatore
preme **OK**. Il pulsante **+** (**Aggiungi un'azione**) ne aggiunge una; per ogni azione, scegli il tipo:

| Azione | Fa | Impostazioni |
|---|---|---|
| **Nessuna azione** | niente | |
| **Riproduci un titolo** | riproduce un titolo dall'inizio | **Titolo** |
| **Vai a un menu** | mostra un menu | **Menu**; **(menu principale)** segue il menu principale anche se lo cambi in seguito |
| **Riproduci da un capitolo** | riproduce un titolo da uno dei suoi capitoli | **Titolo**, **Capitolo** |
| **Scegli la traccia audio** | cambia la traccia audio | **Traccia audio**: il suo numero sul disco |
| **Scegli i sottotitoli** | mostra una traccia di sottotitoli, o nessuna | **Sottotitoli**: il suo numero, o **Disattivati** |

Un pulsante può combinare più azioni: **Scegli la traccia audio** 2, poi **Scegli i sottotitoli** 1, poi
**Riproduci un titolo**: lo spettatore ottiene il film nella seconda lingua con i primi sottotitoli.
L'ordine dell'elenco non conta per le impostazioni, ma:

* un pulsante fa **un solo salto**: viene tenuto solo il primo **Riproduci** o **Vai a**, e le verifiche
  lo segnalano se ce ne sono altri;
* i numeri delle tracce sono quelli della colonna **Sul disco** della [scheda
  Titolo](05-videos-and-titles.md#tracce-audio).

**Sposta su**, **Sposta giù** ed **Elimina l'azione** riordinano e tolgono le azioni. BDStyler riassume le
azioni di un pulsante in una frase, come «Scegli la traccia audio 2 poi Riproduci il titolo «Film»».

### La lingua scelta viene ricordata

Quando un pulsante sceglie una traccia audio o dei sottotitoli, il disco lo ricorda: **ogni titolo
avviato in seguito** riproduce quella traccia, se ha una traccia con quel numero. Un titolo che non ce
l'ha riproduce la sua prima traccia audio, e i suoi sottotitoli **All'avvio**. Così funziona un menu
«Lingue»: lo spettatore sceglie una volta, e tutto il disco segue.

> [!NOTE]
> Il disco ricorda un **numero**, non una lingua. Se la «traccia 2» è l'inglese in un titolo e un
> commento in un altro, lo spettatore otterrà il commento in quest'ultimo. Dai lo stesso ordine alle
> tracce di tutti i titoli.

### Nel menu a comparsa di un titolo

I pulsanti di un [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa) hanno le stesse azioni, con
qualche differenza:

* **Ogni pulsante chiude il menu.** Un pulsante senza azione fa solo questo: dove gli altri menu dicono
  **Nessuna azione**, qui c'è scritto **Chiudi il menu**.
* **Scegli la traccia audio** e **Scegli i sottotitoli** agiscono subito sul film, che continua. Le tracce
  sono quelle del titolo, in un elenco che ne dà i numeri e le lingue. La scelta viene ricordata per i titoli
  avviati in seguito, come sopra. Se il titolo non ha più quella traccia, il pulsante lascia l'audio o i
  sottotitoli come sono, e le verifiche lo dicono.
* **Riproduci da un capitolo** dello stesso titolo ci va senza riavviare il film. Anche i capitoli sono in un
  elenco, con i loro nomi e i loro istanti.
* **Vai a un menu**, e **Riproduci un titolo** o **Riproduci da un capitolo** quando si tratta di un altro
  titolo, escono dal film, come fanno i pulsanti di qualsiasi menu.

## Passare da un pulsante all'altro: la navigazione

Su un lettore, le frecce del telecomando vanno da un pulsante al successivo. Per ogni pulsante e ogni
freccia, BDStyler memorizza il pulsante a cui porta.

* **Calcola la navigazione del menu**, nella scheda **Navigazione** di un pulsante (o del menu, quando non
  c'è niente di selezionato), le calcola tutte a partire dalla posizione dei pulsanti: ↓ va al pulsante più
  vicino sotto, e così via. Rieseguila dopo aver spostato dei pulsanti.
* Per cambiarne una a mano, la scheda **Navigazione** di un pulsante ha un elenco per direzione (**Su**,
  **Giù**, **Sinistra**, **Destra**); **(nessuno)** significa che quella freccia non fa niente.
* **Selezionato all'apertura del menu** rende questo pulsante quello evidenziato quando compare il menu
  (il **Pulsante predefinito** del menu).

**Visualizza › Collegamenti di navigazione** disegna frecce tra i pulsanti, e **Visualizza › Numeri dei
pulsanti** li numera, per controllare i percorsi a colpo d'occhio. Il controllo migliore è la
[simulazione](08-trying-the-disc.md): vai ovunque con le frecce.

Le verifiche della finestra **Compila il disco** ti avvisano di un pulsante che nessuna freccia raggiunge.

## Le miniature video

La sezione **Miniatura video** della scheda **Proprietà** può riservare la parte alta di un pulsante a
un'immagine di un titolo (**Titolo di origine**, **Istante**). Oggi quella zona mostra un simbolo di
riproduzione, nell'editor e sul disco: prendere l'immagine dal video è previsto per una versione
successiva. Per avere subito un'immagine vera, cattura un fotogramma del tuo video con un lettore video,
salvalo come file PNG o JPEG e aggiungilo come **Immagine** sotto il pulsante.

Puoi già scegliere l'**istante** sull'immagine invece di digitarlo: **Scegli sull'immagine…**, sotto
l'istante, apre l'immagine del titolo di origine. Muoviti al suo interno come per i
[capitoli](05-videos-and-titles.md#collocare-i-capitoli-sullimmagine) (cursore, tasti, **‹** e **›**), oppure
digita un istante, poi fai clic su **Scegli questa immagine**. La scelta vale un solo passo per **Ctrl+Z**, e
l'istante è quello di un'immagine del video. Il pulsante è attenuato, con il motivo nel suggerimento, finché
il pulsante non ha un titolo di origine il cui video è stato analizzato.

## I pulsanti nascosti

Un pulsante la cui casella **Visibile** è deselezionata non viene mostrato né masterizzato. Le frecce
degli altri pulsanti che portavano a esso smettono allora di fare qualcosa: fai di nuovo clic su **Calcola
la navigazione del menu**. Le verifiche elencano ogni pulsante nascosto, nel caso uno sia stato nascosto
per errore.

Avanti: [Provare il disco sullo schermo](08-trying-the-disc.md).
