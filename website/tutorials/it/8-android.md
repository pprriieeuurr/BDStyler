+++
title = "Un disco dal telefono"
summary = "Otto video, un modello, un'immagine ISO: a masterizzarla pensa un computer."
goal = "I video di un anno, tolti dal telefono e messi su un disco con un menu. Il telefono crea il disco, un computer lo masterizza."
minutes = 20
needs = [
    "Un telefono o un tablet con Android 8 o una versione successiva",
    "Fino a otto video sul telefono",
    "Il suo caricabatterie",
    "Solo per masterizzare: un computer con [BDStyler](page:download), un disco vergine e un masterizzatore Blu-ray",
]
cover = "android"
cover_alt = "Il menu del disco di esempio: otto video di un anno"
+++

I video più belli della famiglia restano spesso sul telefono. L'app Android di BDStyler ne fa un vero disco Blu-ray, menu compreso. Il telefono fa tutto tranne masterizzare: nessun telefono ha un masterizzatore Blu-ray.

> [!NOTE]
> Finora tutto questo è stato fatto con un solo modello di telefono, un Galaxy S26 Ultra, e con una delle prime versioni dell'app. Se il tuo si comporta in un altro modo, faccelo sapere.

## 1. Installa BDStyler sul telefono

1. Sul telefono, apri la [pagina di download](page:download) di questo sito e scarica il file per Android.
2. Apri il file. Android chiede una volta se il tuo browser può installare app: consentilo, poi installa.

ffmpeg, che converte i video, è già dentro.

## 2. Scegli i tuoi video

Apri BDStyler. In **Disco di video**, tocca **Scegli i video**, scegline fino a otto e conferma con **OK**.

> [!NOTE]
> Molti telefoni recenti filmano in HDR, che BDStyler non converte: sul disco, i colori di questi video risultano pallidi o spenti. Quando filmi per un disco, disattiva l'HDR.

## 3. Scegli un modello

In **Modello**, tocca quello che vuoi. **Ricordi** è fatto per i video che non hanno niente a che fare tra loro: un pulsante per ogni video, fino a otto. Poi tocca **Prepara il disco**.

Il telefono esamina i video e ti dice quanto spazio occuperà il disco, al massimo. Per il lavoro ne serve il doppio: per il disco, poi per la sua immagine. Se il telefono non ha tutto quello spazio, te lo dice subito, non dopo un'ora.

## 4. Scrivi i testi dei menu

1. In **Nome del disco** scrivi, per esempio, «Il nostro anno».
2. Guarda l'elenco dei video, subito sopra. Il telefono li ha messi nell'ordine dei nomi dei file, e mostra qual è «Video 1», «Video 2»…
3. In **Testi dei menu**, scrivi il titolo, poi il nome di ogni pulsante, nello stesso ordine: «La neve», «Il carnevale», «Il giardino»…

## 5. Crea il disco

1. Collega il telefono alla corrente: questo lavoro consuma molta batteria.
2. Lascia disattivata **Modalità bozza**. È veloce, ma i suoi dischi servono solo per le prove, mai per la masterizzazione.
3. Tocca **Compila il disco**.

Il telefono ci mette più o meno quanto durano i video, e spesso di più. Puoi spegnere lo schermo o usare altre app: una notifica mostra a che punto è. Alla fine, il telefono verifica il disco da solo.

## 6. Copia l'immagine su un computer

Il risultato è un solo file, un'immagine ISO, nella cartella `Download/BDStyler` del telefono. Copialo su un computer con un cavo USB, una scheda di memoria o il tuo spazio nel cloud. Un disco pieno è un file che può arrivare a 25 GB: la via più rapida è il cavo.

## 7. Masterizzala

> [!NOTE]
> Finora BDStyler ha masterizzato dischi solo su Windows. Su macOS e Linux, nella finestra che masterizza il disco, potresti preferire **Strumento del sistema**, che affida l'immagine al programma di masterizzazione del tuo sistema.

1. Sul computer, apri BDStyler e fai clic su **Masterizza un'immagine ISO**, nell'elenco a sinistra. Se c'è un progetto aperto, fai prima clic su **File**.
2. Scegli l'immagine che viene dal telefono.
3. Metti un disco vergine nel masterizzatore e fai clic sul pulsante blu **Masterizza**.

![L'immagine arrivata dal telefono, pronta da masterizzare sul computer](android-burn)

Alla fine BDStyler rilegge il disco e lo confronta con l'immagine.

## Per fare di più sul telefono

La parte **Progetti** dell'app apre progetti interi, con i loro menu, i loro titoli e le impostazioni del disco. Su un tablet grande, tenuto in orizzontale, trovi perfino una finestra come quella del computer.

Da BDStyler 2.11.0 puoi anche selezionare più elementi insieme, copiarli e incollarli, provare i menu con un telecomando sullo schermo e creare i tuoi modelli.

> [!WARNING]
> Questo editor non è ancora stato usato su un vero telefono, e su un tablet lo si è solo visto aprirsi. Niente di quello che aggiunge la versione 2.11.0 è stato provato su un telefono o su un tablet. Conserva una copia di un progetto prima di modificarlo lì.

## E adesso?

- [BDStyler su Android](guide:12-android) nella guida dell'utente.
- [Masterizzare senza sprechi](tutorial:test-disc), per provare il disco prima di masterizzarlo una volta per tutte.
