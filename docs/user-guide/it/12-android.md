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
    scegli il menu principale.
  * **Titoli**: aggiungi video, scegli il video di un titolo, regola i suoi capitoli (anche capitoli
    automatici, o quelli del file), le sue tracce audio e i suoi sottotitoli, e che cosa succede alla
    fine. Sotto ogni traccia di sottotitoli disegnata da un testo (un file di sottotitoli, una traccia di
    testo del video), **Colore delle lettere** e **Dimensione delle lettere** le danno un aspetto proprio
    invece di quello del disco (dalla 1.5.0); una traccia a immagini copiata mantiene le immagini che ha, e
    una nota lo dice. **Sfasamento (ms)** sposta tutta la traccia nel tempo, per ogni traccia che va sul
    disco, anche una copiata: un numero positivo la ritarda, uno negativo la anticipa. La tastiera numerica
    del telefono non ha il segno meno, quindi usa i pulsanti **−** e **+**, che la spostano di 100 ms (un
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
simulazione, i tuoi modelli e la masterizzazione.

## Il disco di prova

**Compila un disco di prova** crea un film di 4 secondi con sottotitoli e un menu, lo compila e lo
verifica: un modo rapido per controllare che BDStyler funzioni sul tuo telefono.

## Licenze

La schermata **Licenze** mostra la licenza di ogni componente incluso nell'app, ffmpeg compreso.

Avanti: [Glossario e domande](13-glossary-and-faq.md).
