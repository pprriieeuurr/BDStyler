+++
title = "Un menu da zero"
summary = "Una pagina vuota, un'immagine, pulsanti a tre stati, le frecce del telecomando."
goal = "Un menu disegnato da te dal primo all'ultimo pixel, con quattro pulsanti perfettamente allineati."
minutes = 30
needs = [
    "BDStyler, [installato](page:download) con ffmpeg",
    "Un'immagine di almeno 1920 × 1080 pixel",
    "Quattro video",
]
cover = "menu-from-scratch"
+++

I modelli fanno risparmiare tempo, ma una pagina vuota insegna di più. Alla fine di questo tutorial, i menu non avranno più segreti per te.

## 1. Apri un progetto vuoto

1. Fai clic su **Tutti i modelli** (se c'è un progetto aperto, prima su **File**), scegli **Progetto vuoto**, poi fai clic su **Crea il progetto**.
2. Fai clic su **Aggiungi video** e scegli i quattro film. Vengono aggiunti nell'ordine dei loro nomi: `1 - Primavera`, `2 - Estate`, `3 - Autunno`, `4 - Inverno`.
3. Salva con **Ctrl+S**.

Il disco ha un menu, e in quel menu non c'è ancora niente.

## 2. Mostra le zone di sicurezza

Alcuni televisori tagliano i bordi dell'immagine. Fai clic su **Visualizza** in basso nella finestra, poi su **Zone di sicurezza**: compaiono due cornici. Tieni i pulsanti dentro la più grande e i testi dentro la più piccola. Le cornici servono solo ad aiutarti: sul disco non ci sono.

## 3. Scegli lo sfondo

Fai clic su **Sfondo**, l'ultima riga dei livelli, a sinistra. In **Tipo** scegli **Immagine fissa**, poi fai clic sul pulsante **…** e scegli la tua immagine.

Se non ha la forma di un televisore, decide **Adattamento**: con **Riempi (ritaglia)** l'immagine riempie lo schermo, e ciò che sporge viene tagliato.

## 4. Scrivi il titolo

1. Premi **T**: al centro del menu compare un testo, già selezionato.
2. Scrivi il titolo in **Contenuto**, poi la sua posizione: **X** 160, **Y** 300, larghezza 1600, altezza 160.
3. Nella scheda **Stile**, scegli una **Dimensione** di 120, **Centrato** come **Allineamento**, e spunta **Ombra**.

![Il titolo sull'immagine, con la sua dimensione, il suo allineamento e la sua ombra](menu-from-scratch-title)

Il menu misura 1920 × 1080 pixel, e **X** e **Y** si contano dal suo angolo in alto a sinistra. Qui restano 160 pixel per lato: il titolo è al centro.

## 5. Metti una fascia scura dietro ai pulsanti

I pulsanti si leggono meglio su uno sfondo uniforme.

1. Fai clic su **Forma** nella barra degli strumenti, poi su **Rettangolo** nell'elenco: compare un rettangolo.
2. Nella scheda **Proprietà**, dagli tutta la larghezza: **X** 0, **Y** 760, larghezza 1920, altezza 200.
3. Nella scheda **Stile**, scegli un **Riempimento** molto scuro e abbassa l'opacità del colore a circa il 70%, così l'immagine si vede ancora attraverso. Se la finestra dei colori ha un «Canale alfa» al posto dell'opacità, scrivi lì 180. Imposta **Raggio degli angoli** a 0.
4. Torna nella scheda **Proprietà** e spunta **Bloccato**: ora il mouse non può più spostare la fascia per sbaglio.

## 6. Crea il primo pulsante

1. Premi **B**: compare un pulsante.
2. Scrivi «Primavera» in **Etichetta**, poi la sua posizione: **X** 140, **Y** 810, larghezza 370, altezza 100.
3. Nella scheda **Stile**, **Aspetto (3 stati)** contiene i tre aspetti del pulsante. **Normale** è il pulsante a riposo, **Selezionato** è quello su cui si trova lo spettatore, e **Attivato** è il pulsante nel momento in cui viene premuto.

![Il primo pulsante sulla sua fascia, con i colori dei suoi tre stati](menu-from-scratch-button)

Qui prenditi il tuo tempo: gli altri pulsanti saranno copie di questo.

## 7. Copialo, e allinea tutto

1. Premi **Ctrl+D**: compare una copia, un po' spostata. Fai doppio clic sulla copia e scrivi la sua etichetta, «Estate». Fai lo stesso per «Autunno» e «Inverno».
2. «Inverno» è ancora selezionato: dagli una **X** di 1410. Restano così 140 pixel a destra, quanti ce ne sono a sinistra di «Primavera». Gli altri possono restare dove sono.
3. Seleziona i quattro pulsanti nei livelli, a sinistra: fai clic sul primo, poi tieni premuto **Maiusc** e fai clic sul quarto.
4. Fai clic su **Allinea** nella barra degli strumenti, poi su **Allinea in alto**.
5. Fai di nuovo clic su **Allinea**, poi su **Distribuisci orizzontalmente**: ora tra i quattro pulsanti c'è sempre la stessa distanza.

![L'elenco del pulsante Allinea, con i quattro pulsanti selezionati](menu-from-scratch-align)

Il primo e l'ultimo pulsante non si spostano di lato: sono loro a decidere dove comincia la fila e dove finisce.

## 8. Di' che cosa fa ogni pulsante

Fai clic su «Primavera». Nella scheda **Proprietà**, in **Azioni alla conferma**, fai clic su **+** e scegli **Riproduci un titolo**, poi «1 - Primavera». Fai lo stesso con gli altri tre.

Alla fine di ogni film, il disco torna a questo menu. Si imposta in **Alla fine**, nella scheda **Titolo** di ogni video.

## 9. Traccia il percorso delle frecce

1. Apri la scheda **Navigazione** e fai clic su **Calcola la navigazione del menu**.
2. Fai clic su «Primavera»: **Selezionato all'apertura del menu** è già spuntato, perché è il primo pulsante del menu. Per partire da un altro pulsante, fai clic su quello e spunta la stessa casella.
3. Fai clic su **Visualizza** in basso nella finestra, poi su **Collegamenti di navigazione**, per vedere il percorso da un pulsante all'altro.

![I collegamenti tra i quattro pulsanti](menu-from-scratch-arrows)

**(nessuno)** significa che una freccia non porta da nessuna parte. Qui è giusto così: «Primavera» non ha altri pulsanti né sopra, né sotto, né a sinistra.

## 10. Prova il tuo menu

Premi **F5**. «Primavera» è evidenziato, le frecce passano da una stagione all'altra, **Invio** avvia un film e **Fine** ti riporta al menu. Il tuo menu funziona.

## E adesso?

- [Un film in più lingue](tutorial:languages) aggiunge un menu, e un pulsante per arrivarci.
- [Masterizzare senza sprechi](tutorial:test-disc), per vedere il tuo menu sul televisore.
- [I menu](guide:06-menus) nella guida dell'utente: griglia, righelli, gruppi, livelli.
