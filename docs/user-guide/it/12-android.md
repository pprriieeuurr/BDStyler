# 12. BDStyler su Android

BDStyler funziona anche su telefoni e tablet Android (Android 8 o successivo, processore Arm a 64 bit,
come quasi tutti i telefoni recenti). Crea il disco sul telefono; poi masterizzi la sua immagine ISO su un
computer, perché i telefoni non hanno un masterizzatore Blu-ray.

> [!WARNING]
> Il disco rapido è stato provato su un telefono. L'**editor di progetti** non è ancora mai stato usato su
> un telefono, e su un tablet lo si è solo visto aprirsi, nella terza beta della 2.0: conserva una copia di un
> progetto prima di sovrascriverlo sul telefono e, per favore, segnala ciò che non va.

## Installare

1. Sul telefono, apri l'[ultima versione](https://github.com/pprriieeuurr/BDStyler/releases/latest) e
   scarica `BDStyler-<version>-android-arm64.apk`.
2. Apri il file scaricato. Android chiede, una volta, di consentire al tuo browser (o al tuo gestore di
   file) di installare app sconosciute: consentilo, poi installa.

BDStyler non viene da Google Play, ma è firmato con la chiave del progetto: ogni nuova versione si
installa sopra la precedente e conserva i tuoi dati.

## Un disco dei tuoi video, in fretta

La parte **Disco di video** dell'app crea un disco con pochi tocchi:

1. **Scegli i video**: fino a otto video del telefono, poi **OK**.
2. **Modello**: l'aspetto del menu, come su un computer.
3. **Prepara il disco**: il telefono analizza i video, poi mostra i fotogrammi al secondo del disco e la
   sua dimensione massima. Se al telefono manca spazio, lo dice.
4. Cambia il **Nome del disco** e i **Testi dei menu** (ogni pulsante e ogni testo).
5. **Compila il disco**. La **Modalità bozza** crea un disco rapido, non conforme, solo per provare;
   lasciala disattivata per un disco che masterizzerai.

La compilazione continua a schermo spento e mentre usi altre app; una notifica mostra l'avanzamento.
Richiede all'incirca la durata dei video, spesso di più: tieni il telefono in carica. Alla fine, il
telefono verifica il disco con le stesse verifiche di **Diagnostica un disco** su un computer, e
l'immagine ISO si trova nella cartella `Download/BDStyler` del telefono.

Per masterizzarla: copia l'immagine su un computer (con un cavo USB, una scheda di memoria o una cartella
nel cloud) e poi, in BDStyler sul computer, **File › Masterizza un'immagine ISO** (vedi
[Masterizzare](10-burning.md)).

## Modificare un progetto

La parte **Progetti** apre gli stessi progetti `.bdstyler` del computer, o ne crea di nuovi:

* **Apri un progetto…** apre un progetto copiato sul telefono; **Nuovo progetto…** ne crea uno da un
  modello; **Riprendi** restituisce le modifiche che non erano state salvate.
* Tre schede: **Menu**, **Titoli** e **Disco**.
  * **Menu**: tocca un elemento per selezionarlo, trascinalo per spostarlo, trascina il suo angolo per
    ridimensionarlo. Aggiungi testi, immagini, forme e pulsanti; regola i loro colori, le azioni dei
    pulsanti e la loro navigazione; lo sfondo e la musica del menu; aggiungi, duplica o elimina menu, e
    scegli il menu principale. Un pulsante può mostrare un'immagine
    ([I pulsanti](07-buttons.md#le-immagini-su-un-pulsante)): nel suo **Aspetto**, **Immagine dei tre stati**
    con il suo **Adattamento**, e **Immagine di questo stato** per lo stato scelto sopra di essa;
    **Scegli…** prende un'immagine dal telefono e **Rimuovi** la toglie. Un'immagine che manca viene detta
    sotto il suo nome, e **Applica questo aspetto ai pulsanti del menu** porta con sé le immagini insieme ai
    colori. Un'immagine che manca o che non si può leggere lascia il semplice riquadro per quel pulsante,
    nell'editor e sul disco, come su un computer; un disco la cui immagine c'è ma che l'applicazione non può
    disegnare perché manca ffmpeg non viene creato, come per qualsiasi altra immagine di un menu. Anche gli
    effetti di un testo, di un'immagine e di una forma si regolano
    qui, con gli stessi campi e gli stessi limiti che su un computer: **Contorno**, **Ombra**,
    **Opacità**, **Rotazione** e **Sfumatura** (vedi [I menu](06-menus.md#i-testi)). Il menu viene
    disegnato con essi. I pulsanti **−** e **+** di un angolo fanno il giro: da 345 a 0, e da 0 a 345. I
    due scostamenti di un'ombra possono essere negativi: per questo i loro campi aprono la tastiera delle
    lettere, dove il segno meno si trova tra i simboli (la tastiera numerica di alcuni telefoni non lo
    ha); anche il pulsante **−** scende sotto lo zero. **X** e **Y** aprono la tastiera delle lettere
    anche finché l'elemento inizia prima del menu, cosa che una forma ruotata di un quarto di giro può
    fare. I campi di **Posizione e dimensioni** accettano ciò che mostrano, anche oltre il menu: un
    elemento che inizia sopra il menu, o che è più alto di esso, mantiene il suo numero, e **+** e **−**
    lo cambiano da lì: dopo un passo dell'uno, l'altro lo riporta indietro, a meno che quel passo sia
    stato accorciato a un'estremità (a 0, a 1 per una dimensione, o al bordo destro o inferiore del menu):
    l'altro pulsante fa allora un passo intero, e il numero non è più quello di prima. Un pulsante può non
    fare nulla, o meno di un passo, quando l'elemento raggiunge il bordo destro o inferiore del menu,
    termina pochi pixel prima, lo supera o è più lungo di esso, e dopo che l'elemento è stato modificato
    da qualcosa di diverso da quel campo, per esempio trascinandolo. Se tocchi il numero o annulli una
    modifica, quei limiti vengono ripresi da dove si trova allora l'elemento.
  * **Titoli**: aggiungi video, scegli il video di un titolo, regola i suoi capitoli (anche capitoli automatici,
    o quelli del file), le pagine del suo menu dei capitoli (**Genera il menu dei capitoli**, poi **Aggiorna il
    menu dei capitoli** quando i capitoli cambiano: pagine di 3 colonne per 2 righe, **Indietro** verso il menu
    principale, l'aspetto del menu principale, nessuna immagine del video; vedi [I
    menu](06-menus.md#gestire-i-menu), le pagine non sono ancora state provate su un lettore, e niente porta
    alla prima finché non aggiungi un pulsante **Vai a un menu** verso di essa), le sue tracce audio e i suoi
    sottotitoli, e che cosa succede alla fine.
    Sotto ogni traccia di sottotitoli disegnata da un testo (un file di sottotitoli, una traccia di
    testo del video), **Colore delle lettere** e **Dimensione delle lettere** le danno un aspetto proprio
    invece di quello del disco (dalla 1.5.0); una traccia a immagini copiata mantiene le immagini che ha, e
    una nota lo dice. **Sfasamento (ms)** sposta tutta la traccia nel tempo, per ogni traccia che va sul
    disco, anche una copiata: un numero positivo la ritarda, uno negativo la anticipa. Il campo apre la
    tastiera delle lettere, dove il segno meno si trova tra i simboli, e i pulsanti **−** e **+** la spostano
    di 100 ms (un
    numero negativo scritto sul computer viene mostrato e conservato). **Sottotitoli forzati
    (sperimentale)** contrassegna la traccia come forzata, per una traccia che BDStyler disegna o converte
    (una traccia PGS copiata mantiene i propri indicatori, e l'interruttore è spento per essa); nessun
    lettore è stato provato con essa, e non si sa che cosa faccia un lettore di una traccia forzata a
    sottotitoli disattivati. **Mantieni gli stili del file (sperimentale)** serve per una traccia di un file
    o di un flusso ASS o SSA: viene disegnata con i colori e nei punti che il suo script indica, invece
    dell'aspetto del disco (l'interruttore è spento per qualsiasi altra traccia); nessun lettore è stato
    provato con essa (vedi [Video e titoli](05-videos-and-titles.md#sottotitoli)). Sotto ogni traccia
    audio, **Audio sul disco** sceglie, come sul computer, tra **Convertito in AC-3
    se serve** e **Audio originale (sperimentale)**, e dice che cosa diventa la traccia sul disco (vedi
    [Video e titoli](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale)).
  * **Disco**: il nome del progetto, l'**Etichetta del volume** (il nome del disco), il tipo di disco, la
    qualità video, il **Formato video** (1080, oppure 720p, sperimentale: riprodotto in parte su un solo lettore, solo a 50 immagini al secondo;
    sceglierlo converte i menu e sposta la frequenza dei fotogrammi, come sul computer), la frequenza dei
    fotogrammi (l'elenco è quello del formato), la dimensione, il colore, il contorno e il margine dei
    sottotitoli, e il riquadro dietro di essi (dalla 1.5.0, gli ultimi tre; il riquadro è sperimentale e ha
    la sua nota sotto la riga; sul telefono non c'è l'anteprima), il **Bitrate
    AC-3** (il bitrate dell'audio convertito in AC-3: [Creare il disco](09-making-the-disc.md#codifica)),
    **Normalizza il volume** (dalla 1.3.0: ogni audio codificato viene portato a -23 LUFS, disattivato per
    impostazione predefinita, con una nota sotto le impostazioni che dice che cosa fa), **All'avvio del
    disco**, i colori del progetto e **Controlla**, che elenca i problemi. Il carattere dei sottotitoli scelto
    su un computer viene conservato e salvato, e una nota lo mostra, ma non si può cambiare qui: il
    telefono disegna i sottotitoli con Liberation Sans, e **Controlla** lo dice quando il progetto nomina un
    altro carattere.
* **Annulla** e **Ripeti**, **Salva** e **Salva con nome…**.

Quando compili un progetto sul telefono, viene compilato con le impostazioni che contiene, **Normalizza il
volume** compresa: il telefono misura allora ogni audio con il proprio ffmpeg, e una traccia AC-3 che
sarebbe copiata viene codificata di nuovo, cosa che **Audio sul disco** dice. Il livello è stato verificato
con una misura software su un computer (vedi [Creare il disco](09-making-the-disc.md#codifica)); **la
misura non è ancora stata provata su un telefono**, e la compilazione richiede più tempo con essa.

Un progetto salvato sul telefono mantiene i percorsi usati dal computer. Se un video o un'immagine del
progetto non è sul telefono, l'app lo elenca in **File mancanti**: copiali sul telefono e poi **Cercali
su questo telefono**; vengono ritrovati per nome.

Ciò che il telefono non fa: selezionare più elementi insieme, copiare e incollare da un menu all'altro, la
simulazione, i tuoi modelli e la masterizzazione. Una forma ruotata di un angolo diverso da un quarto di
giro viene disegnata ruotata, ma la cornice intorno a essa, quella che trascini e ridimensioni, è quella
del suo riquadro prima che ruoti.

## Su un tablet

Su uno schermo grande l'editor mostra **la finestra della versione 2.0**, quella del computer: gli
stessi progetti, le stesse modifiche, gli stessi dischi. A decidere è la dimensione della finestra, non
il dispositivo: larga almeno **840 dp e alta 480 dp**. Un tablet in orizzontale le ha. Un telefono in
orizzontale è di solito alto meno di 480 dp, e un tablet in verticale o in schermo diviso è di solito
largo meno di 840 dp: mantengono le tre schede qui sopra, e lo schermo cambia quando la finestra viene
ridimensionata, con il progetto com'era. Su un tablet l'intera app (l'elenco dei progetti, quello dei
video, le licenze) prende i colori della finestra.

* **In alto**: il nome del progetto e se è salvato, il menu **File** (salva, salva con nome, compila,
  chiudi), annulla, ripeti, salva e la **ricerca dei comandi** (con la tastiera: Alt+Q), che trova i
  comandi principali della finestra dal loro nome (File, Modifica, Aggiungi, Organizza, Menu e
  Visualizza, che include lo zoom e le modalità). A destra della barra, due pulsanti mostrano o nascondono il
  pannello laterale e l'ispettore.
* **Barra degli strumenti**: aggiungere un testo, un'immagine, una forma o un pulsante; aggiungere video o
  un menu; allineare l'elemento selezionato e portarlo avanti o indietro. A destra, l'**indicatore del
  disco** dice fin dove può crescere il disco rispetto allo spazio del suo tipo, in blu, ambra o
  rosso; apre **Compila**, con le impostazioni, i colori, i problemi e la compilazione.
* **A sinistra**: i **menu**, come piccole immagini (tocca per aprirne uno, tieni premuto per duplicarlo,
  eliminarlo, renderlo il menu principale o regolare la sua navigazione automatica), i **titoli e video**
  e i **livelli** del menu: quello davanti per primo, con un occhio (mostra o nascondi) e un lucchetto
  (blocca) su ciascuno, e un filtro per tipo.
* **Al centro**: il menu. Pizzica per ingrandire, trascina un dito sullo sfondo grigio per spostarlo; la
  barra in basso ha lo zoom (da 5 % a 800 %), 100 % e **Adatta alla finestra**.
* **A destra**: l'**ispettore**: **Proprietà**, **Titolo**, **Navigazione** e **Stile** di ciò che è
  selezionato (l'elemento, altrimenti il menu, o il titolo scelto nel pannello laterale). Gli effetti di un
  elemento ([I menu](06-menus.md#i-testi)) sono nella sua scheda **Stile**: **Contorno** e **Ombra** di un
  testo, **Opacità** di un'immagine, **Sfumatura** e **Ombra** di una forma; la **Rotazione** di una forma
  è nella sezione **Forma** della scheda **Proprietà**.
* **Scuro o chiaro**: **Visualizza**, nella barra di stato, offre **Come il sistema** (predefinito),
  **Scuro** o **Chiaro**.

La finestra fa le stesse modifiche dell'editor del telefono. Non ancora presenti, rispetto al
computer, tra l'altro: selezionare più elementi, copiare e incollare da un menu all'altro, i tuoi modelli, la griglia
e le zone di sicurezza, i righelli e le guide, il raggruppamento e la distribuzione degli elementi, la
simulazione, la masterizzazione e un colore principale diverso dal blu. I video che scegli per un menu
o un titolo aprono ancora l'elenco del telefono, a schermo intero.

Come sul telefono, una forma ruotata di un angolo diverso da un quarto di giro viene disegnata ruotata,
ma la cornice intorno a essa, quella che trascini e ridimensioni, è quella del suo riquadro prima che
ruoti.

> [!WARNING]
> Un tablet ha mostrato questa finestra una volta, nella terza beta della 2.0 (si è aperta su un nuovo
> progetto), ma non è stato segnalato che un progetto intero vi sia stato modificato, e questa versione è
> stata solo compilata e controllata. Conserva una copia di un progetto prima di salvarci sopra e segnala
> ciò che appare o funziona male.

## Il disco di prova

**Compila un disco di prova** crea un film di 4 secondi con sottotitoli e un menu, lo compila e lo
verifica: un modo rapido per controllare che BDStyler funzioni sul tuo telefono.

## Licenze

La schermata **Licenze** mostra la licenza di ogni componente incluso nell'app, ffmpeg compreso.

Avanti: [Glossario e domande](13-glossary-and-faq.md).
