+++
title = "Masterizzare senza sprechi"
summary = "Prima un disco riscrivibile, poi quello definitivo, riletto e confrontato."
goal = "Un disco provato sul tuo lettore prima di masterizzarlo una volta per tutte, e copie che puoi verificare una per una."
minutes = 20
needs = [
    "Un progetto pronto: vedi [Il tuo primo disco](tutorial:first-disc)",
    "Un masterizzatore Blu-ray",
    "Un BD-RE da 25 GB, che si può cancellare, e un BD-R per il disco definitivo",
    "Il tuo lettore Blu-ray",
]
cover = "test-disc"
cover_alt = "Il menu del disco di esempio: il giro dell'Islanda in quattro video"
+++

Un BD-R si masterizza una volta per tutte. Un BD-RE si cancella e si masterizza di nuovo, centinaia di volte. Fai quindi come i professionisti: prova su un BD-RE, poi consegna su un BD-R. Questo tutorial ti mostra anche i controlli che scoprono un errore prima che ti costi un disco.

Il disco di esempio è un giro dell'Islanda, in quattro brevi video. Qui la brevità conviene: una prova che dura cinque minuti è una prova che farai davvero.

## 1. Leggi le verifiche

Apri il tuo progetto e fai clic su **Compila**. In **Verifiche**, ogni riga ha un simbolo:

- Un cerchio rosso con un punto esclamativo ferma tutto: un video che manca, un menu senza pulsanti. La riga dice che cosa fare.
- Un triangolo arancione è un avviso: il disco si può creare, ma qualcosa sarà diverso da come forse te lo aspetti.
- Un segno di spunta verde è una buona notizia: per esempio, che tutto sta sul disco.
- Una «i» grigia ti informa e basta, per esempio sulla qualità dei video.

![Quattro avvisi sui fotogrammi al secondo, e il pulsante che li risolve tutti](test-disc-checks)

Qui i quattro avvisi dicono la stessa cosa: i video sono a 25 fotogrammi al secondo e il disco a 23,976. La riga blu propone il rimedio. Fai clic su **Usa 25 fps**, e i quattro avvisi spariscono. Al loro posto ne compare uno solo: i dischi a 25 fotogrammi al secondo sono stati provati su un solo lettore. È un buon motivo per provare prima il tuo su un BD-RE.

## 2. Crea il disco, con la sua immagine

1. Lascia selezionata la casella dell'immagine ISO. L'immagine è un solo file che contiene tutto il disco: è quella che masterizzerai, ed è con quella che confronterai i dischi.
2. Lascia **Modalità bozza** senza spunta. È veloce, ma il risultato va bene solo per dare un'occhiata sul computer, mai per un disco.
3. Fai clic sul pulsante blu **Compila**.

## 3. Passa alla diagnostica

Alla fine compare **Completato.** Fai clic su **Diagnostica il disco**: la diagnostica parte da sola.

![La diagnostica: che cosa contiene il disco, e il risultato di tutte le verifiche](test-disc-diagnosis)

BDStyler apre il disco come se non lo avesse mai visto: conta i video, i menu e le lingue, segue i pulsanti e confronta tutto con il tuo progetto. Se il tuo ffmpeg include libbluray, la libreria usata da VLC, BDStyler apre il disco anche con quella.

Quando hai letto il risultato, chiudi questa finestra.

## 4. Guardalo sul computer

VLC apre la cartella del disco o l'immagine ISO. È un buon modo per controllare i video, l'audio e i sottotitoli. Non giudicare i menu da lì: VLC non mostra tutti i tipi di menu Blu-ray. Per quelli usa la simulazione, con **F5**.

## 5. Masterizza il BD-RE

> [!NOTE]
> Finora BDStyler ha masterizzato dischi solo su Windows, e con un unico modello di masterizzatore. Su macOS e Linux non è ancora stata provata nessuna masterizzazione: lì, nella finestra che masterizza il disco, potresti preferire **Strumento del sistema**, che affida l'immagine al programma di masterizzazione del tuo sistema.

1. Metti il BD-RE nel masterizzatore. Fai clic su **Masterizza** in alto nella finestra, poi su **Masterizza un'immagine ISO**.
2. Scegli l'immagine che hai appena creato. È accanto al tuo progetto e si chiama `BDSTYLER.iso`.
3. Lascia **Velocità** su **Automatica**, e la spunta su **Verifica il disco dopo la masterizzazione**.
4. Fai clic sul pulsante blu **Masterizza**.

Un BD-RE nuovo viene prima formattato, ed è una cosa rapida. Poi la scrittura è circa due volte più lenta che su un BD-R. La verifica che segue rilegge tutto ciò che è stato scritto.

## 6. Provalo sul lettore

Questa è l'unica prova che conta. Siediti sul divano, telecomando in mano, e segui questo elenco:

1. Il menu compare da solo, ed è evidenziato il pulsante giusto.
2. Le frecce vanno dove ti aspetti, e si può raggiungere ogni pulsante.
3. Ogni pulsante fa quello che dice: il video, il capitolo, la lingua.
4. Alla fine di ogni video, il disco va dove vuoi tu.
5. Il tasto che riporta al menu funziona durante un video.
6. I testi si leggono anche dal divano, e ai bordi non è tagliato niente.

Prendi nota di quello che vuoi cambiare.

E se il lettore non legge affatto il disco? Alcuni lettori non leggono i BD-RE: prova con un BD-R prima di cercare un errore.

## 7. Correggi, e masterizza di nuovo

Modifica il tuo progetto e crea di nuovo il disco. BDStyler non scrive sopra l'immagine precedente: la nuova si chiama `BDSTYLER_2.iso`, quella dopo `BDSTYLER_3.iso`.

Rimetti lo stesso BD-RE nel masterizzatore e masterizza la nuova immagine. BDStyler vede che il disco non è vuoto e ti chiede conferma prima di cancellarlo. Solo su macOS non può vedere che cosa contiene un disco.

![Prima di cancellare un disco, BDStyler dice che cosa contiene e ti chiede conferma](test-disc-erase)

Tutti i dischi creati su un computer si chiamano «BDSTYLER»: assicurati che questo sia la tua prova precedente, poi rispondi **Sì**. Ricomincia tutte le volte che serve: questo disco è fatto apposta.

## 8. Masterizza il disco definitivo

Sul televisore è tutto a posto? Metti un BD-R nel masterizzatore e masterizza l'immagine della tua ultima prova, quella con il numero più alto. Alla fine conta una sola riga:

![Il risultato della verifica: il disco è identico all'immagine](test-disc-verified)

**Disco masterizzato e verificato: è identico all'immagine.** Non c'è un solo byte di differenza. Se ti servono più dischi, imposta **Copie**: ognuno viene verificato allo stesso modo. Finora questo è stato provato solo con un masterizzatore simulato.

> [!TIP]
> Conserva l'immagine ISO. Tra un anno, metti un disco nel masterizzatore, fai clic su **Masterizza**, poi su **Masterizza un'immagine ISO**, scegli l'immagine e fai clic su **Verifica un disco**: BDStyler rilegge il disco e ti dice se è ancora buono. Anche questo è stato provato solo con un masterizzatore simulato, e non funziona su macOS.

## 9. Parlaci del tuo lettore

Finora solo due lettori hanno letto dischi creati con BDStyler, ed erano quasi tutti dischi della versione 1. Buono o cattivo, il tuo risultato vale molto per la prossima persona che ha lo stesso lettore. [Dicci](guide:11-troubleshooting#getting-help) la marca, il modello e che cosa ha funzionato.

## E adesso?

- [Masterizzare](guide:10-burning) nella guida dell'utente: quali dischi comprare, perché 2×, e tutte le impostazioni.
- [La masterizzazione non è riuscita](guide:11-troubleshooting#the-burn-failed): che cosa provare dopo.
- [Che cosa è stato provato, e su che cosa](advanced:10-compatibility-and-limits#what-was-tried-on-what): i lettori, il masterizzatore, i sistemi (in inglese).
