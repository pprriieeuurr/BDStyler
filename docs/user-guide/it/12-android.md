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
    ha); anche il pulsante **−** scende sotto lo zero.
  * **Titoli**: aggiungi video, scegli il video di un titolo, regola i suoi capitoli (anche capitoli
    automatici, o quelli del file), le sue tracce audio e i suoi sottotitoli, e che cosa succede alla
    fine.
  * **Disco**: il nome del progetto, l'**Etichetta del volume** (il nome del disco), il tipo di disco, la
    qualità video, i fotogrammi al secondo, la dimensione e il colore dei sottotitoli, **All'avvio del
    disco**, i colori del progetto e **Controlla**, che elenca i problemi.
* **Annulla** e **Ripeti**, **Salva** e **Salva con nome…**.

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
