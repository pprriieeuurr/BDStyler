# 12. BDStyler su Android

BDStyler funziona anche su telefoni e tablet Android (Android 8 o successivo, processore Arm a 64 bit,
come quasi tutti i telefoni recenti). Crea il disco sul telefono; poi masterizzi la sua immagine ISO su un
computer, perché i telefoni non hanno un masterizzatore Blu-ray.

> [!WARNING]
> Il disco rapido è stato provato su un telefono. L'**editor di progetti** non è ancora mai stato usato su
> un telefono: conserva una copia di un progetto prima di sovrascriverlo sul telefono e, per favore,
> segnala ciò che non va.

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
    scegli il menu principale. Anche gli effetti di un testo, di un'immagine e di una forma si regolano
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
  * **Titoli**: aggiungi video, scegli il video di un titolo, regola i suoi capitoli (anche capitoli
    automatici, o quelli del file), le sue tracce audio e i suoi sottotitoli, e che cosa succede alla
    fine. Sotto ogni traccia audio, **Audio sul disco** sceglie, come sul computer, tra **Convertito in AC-3
    se serve** e **Audio originale (sperimentale)**, e dice che cosa diventa la traccia sul disco (vedi
    [Video e titoli](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale)).
  * **Disco**: il nome del progetto, l'**Etichetta del volume** (il nome del disco), il tipo di disco, la
    qualità video, il **Formato video** (1080, oppure 720p, sperimentale: riprodotto in parte su un solo lettore, solo a 50 immagini al secondo;
    sceglierlo converte i menu e sposta la frequenza dei fotogrammi, come sul computer), la frequenza dei
    fotogrammi (l'elenco è quello del formato), la dimensione e il colore dei sottotitoli, il **Bitrate
    AC-3** (il bitrate dell'audio convertito in AC-3: [Creare il disco](09-making-the-disc.md#codifica)),
    **Normalizza il volume** (dalla 1.3.0: ogni audio codificato viene portato a -23 LUFS, disattivato per
    impostazione predefinita, con una nota sotto le impostazioni che dice che cosa fa), **All'avvio del
    disco**, i colori del progetto e **Controlla**, che elenca i problemi.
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

## Il disco di prova

**Compila un disco di prova** crea un film di 4 secondi con sottotitoli e un menu, lo compila e lo
verifica: un modo rapido per controllare che BDStyler funzioni sul tuo telefono.

## Licenze

La schermata **Licenze** mostra la licenza di ogni componente incluso nell'app, ffmpeg compreso.

Avanti: [Glossario e domande](13-glossary-and-faq.md).
