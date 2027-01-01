+++
title = "Un film in più lingue"
summary = "Due tracce audio, sottotitoli in due lingue e un menu per scegliere."
goal = "Un film in italiano e in inglese, con o senza sottotitoli, e un menu in cui lo spettatore sceglie una volta per tutto il disco."
minutes = 20
needs = [
    "BDStyler, [installato](page:download) con ffmpeg",
    "Un file video che contiene due tracce audio",
    "Due file di sottotitoli, per esempio `.srt`",
    "Saper aggiungere un video: vedi [Il tuo primo disco](tutorial:first-disc)",
]
cover = "languages"
+++

Con un Blu-ray, lo spettatore può cambiare l'audio e i sottotitoli con il telecomando, ma solo andando a tentoni. Un menu che dice «Italiano», «Inglese» e «Inglese con sottotitoli» è molto più comodo. Ecco come farne uno.

> [!NOTE]
> BDStyler usa le tracce audio che si trovano dentro il file video. Se la seconda lingua è in un file a parte, prima riunisci tutto in un solo file video, con un programma come MKVToolNix.

## 1. Crea il progetto

1. Fai clic su **Tutti i modelli** (se c'è un progetto aperto, prima su **File**), scegli **Film**, poi la combinazione di colori **Blu notte**, e fai clic su **Crea il progetto**.
2. Fai doppio clic su **Film** nell'elenco a sinistra e scegli il tuo film.
3. Salva accanto al film con **Ctrl+S**.

Nelle immagini di questo tutorial, il menu ha già i suoi testi e una foto: [Il tuo primo disco](tutorial:first-disc#5-write-your-texts) mostra come aggiungerli.

## 2. Controlla le tracce audio

Fai clic su **Film** nell'elenco a sinistra e scorri la scheda **Titolo** fino a **Tracce audio**: ogni riga è una traccia audio del file. Guarda due colonne:

- **Lingua** è un codice di tre lettere: `ita` per l'italiano, `eng` per l'inglese. Se una riga dice `und`, fai doppio clic su quella riga e correggila: i lettori mostrano questa lingua.
- **Disco** è il numero della traccia sul disco. Prendi nota di questi numeri: ti serviranno per i pulsanti, a meno che scelgano per lingua (passo 8).

La prima traccia è quella che si sente quando non si sceglie niente. Le frecce sotto la tabella cambiano l'ordine.

## 3. Aggiungi i sottotitoli

Subito sotto, in **Sottotitoli**, fai clic su **Aggiungi** e scegli i tuoi due file. BDStyler legge la lingua nel loro nome: `La traversata.it.srt` è in italiano, `La traversata.en.srt` in inglese.

![Due tracce audio e due tracce di sottotitoli, ognuna con la sua lingua e il suo numero sul disco](languages-tracks)

Lascia **All'avvio** com'è: il film parte senza sottotitoli, a meno che un pulsante non li richieda.

## 4. Crea un menu a partire da un altro

Il menu dei capitoli ha già l'aspetto che vuoi. Copialo.

1. Fai clic sul menu **Capitoli** a sinistra, poi su una parte vuota del menu stesso: i tasti per copiare funzionano solo lì. Premi **Ctrl+A** per selezionare tutto, poi **Ctrl+C**.
2. Fai clic su **Nuovo menu** nella barra degli strumenti, poi premi **Ctrl+V**. C'è tutto, allo stesso posto.
3. Manca solo lo sfondo. Fai clic su **Sfondo**, l'ultima riga dei livelli, e dagli l'immagine degli altri menu. Se hanno solo un colore, scrivi il suo codice: qui è `#08101F`.
4. Fai doppio clic sul titolo del menu. A destra, sostituisci il testo di **Contenuto** con «LINGUE».
5. Fai clic su un pulsante della seconda fila, tieni premuto **Ctrl** e fai clic sugli altri due, poi premi **Canc**.
6. Scrivi una nuova **Etichetta** per i tre che restano: «Italiano», «Inglese», «Inglese con sottotitoli».

Fai clic destro sul nuovo menu a sinistra, scegli **Rinomina** e chiamalo «Lingue». Questo nome serve solo a te.

## 5. Di' che cosa fa ogni pulsante

Questi pulsanti avviano ancora un capitolo. Fai clic sul primo. Nella scheda **Proprietà**, in **Azioni alla conferma**, cambia la sua azione e aggiungine altre due con il pulsante **+**:

1. **Scegli la traccia audio**, con il numero 1.
2. **Scegli i sottotitoli**, su **Disattivati**.
3. **Vai a un menu**, su **(menu principale)**.

Gli altri due pulsanti hanno le stesse tre azioni, con altri numeri:

| Pulsante | Traccia audio | Sottotitoli |
|---|---|---|
| Italiano | 1 | Disattivati |
| Inglese | 2 | Disattivati |
| Inglese con sottotitoli | 2 | 1 |

![Il terzo pulsante sceglie la seconda traccia audio e i primi sottotitoli, poi torna al menu principale](languages-button)

> [!TIP]
> Un pulsante fa un solo salto. Mettilo per ultimo: prima le scelte, poi il menu o il film.

> [!NOTE]
> Da BDStyler 2.11.0 puoi anche scegliere una traccia per lingua: metti **Scegli per** su **Lingua** e poi scegli la **Lingua**. Il passo 8 spiega quando serve.

## 6. Porta lo spettatore a questo menu

1. Torna al menu principale. Fai clic sul pulsante **Capitoli** e premi **Ctrl+D** per copiarlo.
2. Trascina la copia sotto gli altri due e scrivi «Lingue» in **Etichetta**.
3. La sua azione è già **Vai a un menu**: scegli «Lingue» nell'elenco.
4. Nella scheda **Navigazione**, fai clic su **Calcola la navigazione del menu**. Fallo anche nel nuovo menu.

![Il terzo pulsante del menu principale porta alle lingue](languages-main)

## 7. Prova le scelte

Apri il menu «Lingue» e premi **F5**. Scegli «Inglese con sottotitoli» con le frecce e premi **Invio**: eccoti di nuovo nel menu principale. Premi **Invio** su **Riproduci**.

![La simulazione dice con quale traccia audio e con quali sottotitoli parte il film](languages-simulation)

La simulazione mostra le tracce con cui partirebbe il film: la seconda traccia audio e i primi sottotitoli. Prova allo stesso modo gli altri due pulsanti.

## 8. Attenzione all'ordine delle tracce

Il disco ricorda la scelta per tutti i video che seguono. Con un numero di traccia, ricorda un *numero*, non una lingua. Se l'inglese è la seconda traccia del film e la prima di un extra, l'extra parlerà italiano.

Dai quindi alle tracce lo stesso ordine in tutti i video del disco, con le frecce sotto le tabelle. Oppure scegli per lingua: in **Scegli la traccia audio** e **Scegli i sottotitoli**, metti **Scegli per** su **Lingua**. Ogni video prende allora la sua prima traccia in quella lingua, qualunque sia l'ordine. Un video senza quella lingua riproduce la sua prima traccia audio e conserva i suoi sottotitoli, e le **Verifiche** te lo segnalano. Per disattivare i sottotitoli, lascia **Numero di traccia** con **Disattivati**. La scelta per lingua è una novità di BDStyler 2.11.0 e non è ancora stata provata su nessun lettore da salotto.

## E adesso?

- [Menu a modo tuo](tutorial:look), per dare più carattere a questo menu.
- [Le tracce audio](guide:05-videos-and-titles#audio-tracks) e [i sottotitoli](guide:05-videos-and-titles#subtitles) nella guida dell'utente: la dimensione e il colore dei sottotitoli, il loro sfasamento, l'audio lasciato com'è.
