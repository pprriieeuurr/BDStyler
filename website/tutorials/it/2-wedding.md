+++
title = "Il disco del matrimonio"
summary = "Quattro video da guardare uno alla volta o di seguito, la vostra foto dietro al menu, i vostri nomi sopra."
goal = "Tutta la giornata in quattro parti, da guardare una alla volta o di seguito, un menu con i vostri nomi e la vostra foto, e le copie per la famiglia."
minutes = 20
needs = [
    "BDStyler, [installato](page:download) con ffmpeg",
    "I video della giornata",
    "Una foto della giornata",
    "Dischi vergini e un masterizzatore Blu-ray, solo per gli ultimi due passi",
]
cover = "wedding"
+++

Emma e Marco si sono sposati il 13 giugno 2026. I loro quattro video durano 2 ore e 40 minuti: con una durata così bisogna tenere d'occhio lo spazio, e questo tutorial mostra come fare. Se non hai mai fatto un disco, comincia da [Il tuo primo disco](tutorial:first-disc).

## 1. Numera i video nell'ordine della giornata

Copia i video e la foto in una cartella del tuo computer, non su una chiavetta USB. Poi metti un numero davanti al nome di ogni video: `1 - Cerimonia`, `2 - Aperitivo`, `3 - Pranzo`, `4 - Festa`. BDStyler aggiunge i video nell'ordine dei loro nomi, così ognuno va da solo nel suo slot.

## 2. Scegli il modello Matrimonio

Fai clic su **Tutti i modelli** (se c'è un progetto aperto, prima su **File**), scegli **Matrimonio**, poi una delle sue tre combinazioni di colori. Questo tutorial usa **Rosa cipria**. Fai clic su **Crea il progetto**.

## 3. Aggiungi i quattro video in una volta

Fai clic su **Aggiungi video** nella barra degli strumenti, seleziona i quattro file e aprili.

![I quattro video hanno riempito i quattro slot del modello](wedding-titles)

Ognuno ha riempito il suo slot, e i pulsanti del menu portano già ai video. Ne hai meno di quattro? Fai clic su **Rimuovi gli slot vuoti**, il piccolo pulsante con il segno meno sopra l'elenco. Ne hai di più? Gli altri si aggiungono in fondo, e servirà un pulsante per ciascuno: [Una stagione intera](tutorial:series) mostra come fare.

Salva il progetto con **Ctrl+S**, accanto ai video.

## 4. Scrivi i nomi e la data

Fai doppio clic sui nomi nel menu e, a destra, sostituisci il testo di **Contenuto** con i vostri. Fai lo stesso con la data. Anche i pulsanti si rinominano così: il loro testo è la loro **Etichetta**.

## 5. Stendi la foto dietro ai testi

La foto potrebbe fare da sfondo al menu, ma nasconderebbe i colori del modello. Stendila invece su tutto il menu, quasi trasparente: i colori si vedono attraverso, e i nomi restano facili da leggere.

1. Fai clic su **Immagine** nella barra degli strumenti e scegli la foto.
2. Nella scheda **Proprietà**, scrivi la posizione e le dimensioni: **X** 0, **Y** 0, larghezza 1920, altezza 1080.
3. In **Adattamento** scegli **Riempi (ritaglia)**: la foto copre tutto il menu, senza deformarsi.
4. Nella scheda **Stile**, abbassa l'**Opacità** a circa il 30%.
5. Fai clic su **Secondo piano** nella barra degli strumenti: la foto va dietro a tutto il resto. Se la barra mostra icone senza nome, ferma il puntatore su una di esse per leggere che cosa fa.
6. Spunta **Bloccato**, nella scheda **Proprietà**. Ora puoi fare clic sui testi senza spostare la foto.

![La foto dietro ai nomi, con l'opacità al 30%](wedding-photo)

## 6. Guarda come «Riproduci tutto» fa scorrere la giornata

Fai clic su **Riproduci tutto**, nel menu. Nella scheda **Proprietà**, in **Azioni alla conferma**, la sua azione è **Riproduci titoli di seguito**, e l'elenco **Titoli riprodotti di seguito** contiene le quattro parti, numerate nell'ordine in cui partono: la cerimonia, l'aperitivo, il pranzo e la festa. Ci ha già pensato il modello. Togli la spunta a una parte per lasciarla fuori, o cambia l'ordine con le frecce.

Una parte scelta con il suo pulsante parte da sola, poi torna il menu: è quello che dice **Alla fine**, nella scheda **Titolo** di ogni video.

![«Riproduci tutto» e i titoli che riproduce, nel loro ordine](wedding-play-all)

Prova: premi **F5**, poi **Invio** su **Riproduci tutto**. Premi il tasto **Fine** per saltare alla fine di ogni parte, e guarda che cosa viene dopo. **F5** ferma la simulazione. Nessun lettore da salotto è ancora stato provato con questa azione: controllala sul tuo al passo 8.

## 7. Fai stare tutto su un disco

Guarda l'indicatore in alto nella finestra. Con 2 ore e 40 minuti di video è rosso: conta lo spazio massimo che i video potrebbero occupare.

Fai clic sull'indicatore e scegli **Adattato al disco**. BDStyler calcola allora la qualità che riempie il disco, senza andare oltre. Su un disco da 25 GB, 2 ore e 40 minuti di video hanno ancora un'ottima immagine.

> [!NOTE]
> A quel punto l'indicatore diventa color ambra: il disco sarà quasi pieno. Con BDStyler non è ancora stato masterizzato nessun disco così pieno: un motivo in più per cominciare da uno solo.

## 8. Crea il disco, e masterizzane uno

1. Fai clic su **Compila**, leggi le **Verifiche**, poi fai clic sul pulsante blu **Compila**. Ci vuole più o meno quanto durano i video, spesso di più.
2. Alla fine, fai clic su **Diagnostica il disco**. Leggi il risultato, poi chiudi quella finestra.
3. Fai clic su **Masterizza** in alto nella finestra, poi su **Masterizza un'immagine ISO**, e scegli l'immagine che BDStyler ha appena creato, accanto al tuo progetto.
4. Masterizza un solo disco e provalo sul lettore del salotto: ogni pulsante, e **Riproduci tutto** da una parte alla successiva.

> [!TIP]
> Fai questo primo disco su un BD-RE, che si può cancellare. [Masterizzare senza sprechi](tutorial:test-disc) mostra come fare.

## 9. Masterizza le copie

È tutto come lo vuoi? Fai clic su **Masterizza**, poi su **Masterizza un'immagine ISO**, e scegli di nuovo la stessa immagine. In **Copie** metti il numero di dischi, poi fai clic sul pulsante blu **Masterizza**.

![Cinque copie richieste, nella finestra che masterizza il disco](wedding-copies)

BDStyler verifica ogni disco, lo espelle e chiede il successivo. Inserisci un disco vergine e chiudi il cassetto: la masterizzazione successiva parte da sola.

> [!NOTE]
> Le serie di copie sono state provate solo con un masterizzatore simulato: resta nei paraggi per i primi due dischi. Su macOS e Linux non è ancora stata provata nessuna masterizzazione; su macOS, masterizza le copie una alla volta.

Scrivi sui dischi con un pennarello fatto apposta, e non incollarci mai un'etichetta di carta: può sbilanciare il disco nel lettore.

## E adesso?

- [Menu a modo tuo](tutorial:look): contorni, ombre, forme e musica.
- [Condividere un modello](tutorial:share-a-template), per usare lo stesso menu per un altro matrimonio.
