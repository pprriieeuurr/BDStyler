+++
title = "Una stagione intera"
summary = "Sei episodi, e un pulsante che li riproduce tutti."
goal = "Un menu con sei episodi, «Riproduci tutto» e un pulsante in più per il making of: oltre due ore e mezza su un solo disco."
minutes = 20
needs = [
    "BDStyler, [installato](page:download) con ffmpeg",
    "I tuoi episodi, e un altro video",
    "Aver seguito [Il tuo primo disco](tutorial:first-disc), o conoscere già un po' la finestra",
]
cover = "series"
+++

Una serie, un corso, le partite di una stagione: quando più video dello stesso tipo si guardano uno dopo l'altro, il modello **Serie** ha già fatto quasi tutto il lavoro. Questo tutorial aggiunge ciò che gli manca: un pulsante per un settimo video.

## 1. Dai un nome agli episodi

`Episodio 1`, `Episodio 2`, e così via. Non serve uno zero davanti: BDStyler sa che `Episodio 2` viene prima di `Episodio 10`. Il video in più si chiama `Making of`, così arriva per ultimo.

## 2. Crea il progetto e aggiungi tutto

1. Fai clic su **Tutti i modelli** (se c'è un progetto aperto, prima su **File**), scegli **Serie**, poi la combinazione di colori **Viola**, e fai clic su **Crea il progetto**.
2. Fai clic su **Aggiungi video**, seleziona i sette file e aprili.
3. Salva con **Ctrl+S**.

![I sei episodi nei loro slot, e il making of aggiunto in fondo](series-titles)

I primi sei video hanno riempito i sei slot. Il settimo è diventato un nuovo *titolo*, in fondo all'elenco: BDStyler chiama così ogni video del disco. Per ora nessun pulsante porta lì.

## 3. Scrivi i testi

Fai doppio clic sul titolo della serie e, a destra, sostituisci il testo di **Contenuto** con il tuo. Poi fai doppio clic sul pulsante di ogni episodio e scrivi il suo nome in **Etichetta**: «1. La lettera», «2. La chiave»…

## 4. Dai un pulsante al settimo video

Il modo più rapido è copiare un pulsante che ha già l'aspetto giusto.

1. Fai clic su **Riproduci tutto**, poi premi **Ctrl+D**: compare una copia, un po' spostata.
2. Nella scheda **Proprietà**, scrivi la sua posizione: **X** 640, e **Y** 290, come il primo. Ora i due pulsanti sono allineati.
3. In **Etichetta** scrivi «Making of».
4. In **Azioni alla conferma**, la copia riproduce ancora gli episodi di seguito, come «Riproduci tutto». Subito sotto, metti **Azione** su **Riproduci un titolo**, poi, in **Titolo**, scegli «Making of».

![Il nuovo pulsante, con la sua posizione, la sua etichetta e il titolo che riproduce](series-button)

## 5. Di' alle frecce dove andare

Su un telecomando, ogni freccia deve portare da un pulsante a un altro. Il nuovo pulsante non fa ancora parte di questi percorsi.

1. Apri la scheda **Navigazione** e fai clic su **Calcola la navigazione del menu**. BDStyler ricava ogni freccia dalla posizione dei pulsanti.
2. Per vedere il risultato, fai clic su **Visualizza** in basso nella finestra, poi su **Collegamenti di navigazione**.

![Le frecce del telecomando, disegnate tra i pulsanti](series-arrows)

I numeri sui pulsanti, come queste frecce, sono lì solo per aiutarti: non finiscono mai sul disco.

## 6. Tieni d'occhio lo spazio

Sei episodi da 25 minuti e un making of fanno 2 ore e 45 minuti di video. L'indicatore in alto nella finestra è rosso: nel peggiore dei casi, tutto questo non ci starebbe.

![L'indicatore è rosso, e il suo elenco propone un altro disco o un'altra qualità](series-size)

Fai clic sull'indicatore e scegli **Adattato al disco**: BDStyler calcolerà la qualità che riempie il disco, e niente di più. Se hai dischi da 50 GB, scegli anche **BD-50 (50 GB, due strati)**: i video avranno il doppio dello spazio.

> [!NOTE]
> Su un disco da 25 GB, a quel punto l'indicatore diventa color ambra: il disco sarà quasi pieno. Con BDStyler non è ancora stato masterizzato nessun disco così pieno, e nessun disco da 50 GB.

## 7. Prova la stagione

Premi **F5**, vai su **Riproduci tutto** e premi **Invio**. Parte il primo episodio. Premi il tasto **Fine** per saltare alla sua fine: arriva il secondo, poi il terzo, fino al sesto, che riporta al menu.

Poi prova un episodio a metà stagione. Parte subito e, quando finisce, torna il menu: solo «Riproduci tutto» riproduce gli episodi di seguito. Fai clic su **Riproduci tutto** per vedere quali, in **Titoli riprodotti di seguito**: spunta lì «Making of» se vuoi che segua il sesto episodio. Nessun lettore da salotto è ancora stato provato con questa azione: controllala sul tuo dopo aver masterizzato il disco.

Infine raggiungi il pulsante «Making of» con le frecce e premi **Invio**.

## 8. Crea il disco

Fai clic su **Compila**, leggi le **Verifiche** e continua come per [il tuo primo disco](tutorial:first-disc#9-make-the-disc).

## E adesso?

- [Un film in più lingue](tutorial:languages), se i tuoi episodi hanno due tracce audio.
- [Masterizzare senza sprechi](tutorial:test-disc), prima di masterizzare la stagione una volta per tutte.
