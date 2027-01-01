# 9. Creare il disco

**Compila** trasforma il progetto in un vero disco, sul tuo disco fisso: i video vengono convertiti nel
formato Blu-ray, vengono disegnati i menu e i sottotitoli, e vengono scritti i file del disco, che poi
vengono riuniti in un'immagine ISO pronta da masterizzare. Non viene ancora masterizzato niente.

Apri la finestra **Compila il disco** con **Compila** nella barra degli strumenti, **File › Compila il
disco** o **Ctrl+Maiusc+B**. Prima salva il progetto: BDStyler salva una copia delle tue modifiche prima
di compilare, ma un progetto salvato è più sicuro.

![La finestra Compila il disco una volta scritto il disco: le verifiche, il registro e i pulsanti che aprono la cartella, diagnosticano o masterizzano il disco](../../images/it/compile-dialog.webp)

## Output

* **Cartella del disco**: la cartella in cui viene scritto il disco. Deve essere vuota o non esistere
  ancora; BDStyler propone un nome libero accanto al progetto, o nella cartella che hai scelto per i tuoi
  dischi. Conterrà due cartelle, `BDMV` e `CERTIFICATE`: il disco, esattamente come verrà masterizzato. La
  **stella** accanto a **Sfoglia…** ricorda la cartella che contiene questa (una cartella vuota scelta da te
  viene ricordata essa stessa, e il disco vi va dentro): i prossimi dischi vi vengono proposti (un secondo
  clic torna accanto al progetto). La cartella si sceglie anche in **File › Preferenze**, sotto **Dischi
  compilati**.
* **Crea anche un'immagine ISO (UDF 2.50, riletta e verificata)**: il disco riunito in un unico file
  `.iso`, quello che si masterizza. Lasciala selezionata. Una volta fatta l'immagine, BDStyler la rilegge
  per verificarla. È anche ciò che permette di verificare più tardi un disco masterizzato ([Verificare un
  disco](10-burning.md#verificare-un-disco)). BDStyler ricorda la tua scelta per i prossimi dischi.
* **Immagine ISO**: dove va l'immagine, proposta accanto alla cartella del disco.
* **Masterizza il disco alla fine della compilazione**: selezionala per masterizzare senza aspettare, se
  c'è già un disco vergine nel masterizzatore (vedi [Masterizzare](10-burning.md)).

## Codifica

Queste impostazioni vengono salvate con il progetto.

* **Disco**: **BD-25 (25 GB, uno strato)**, **BD-50 (50 GB, due strati)** o, dalla 2.6.0, **DVD-5 AVCHD
  (4,7 GB, uno strato)** o **DVD-9 AVCHD (8,5 GB, due strati)**, per creare il disco su un DVD (sperimentale,
  vedi [Dischi AVCHD su DVD](#dischi-avchd-su-dvd-sperimentale)): il disco vergine che masterizzerai.
  BDStyler verifica che il disco possa contenere tutto.
* **Video**: come vengono convertiti i video.
  * **Qualità standard (CRF 19)**: una qualità costante, molto buona, con le impostazioni Blu-ray di
    x264. La dimensione dipende dai video. Quasi sempre la scelta giusta.
  * **Alta qualità (CRF 17)**: un'immagine ancora più fedele, e file più grandi.
  * **Adattato al disco**: BDStyler calcola la qualità che riempie il disco scelto, senza superarlo.
    Utile quando i video sono lunghi: tre ore di video su un BD-25, per esempio. Le verifiche ti avvisano
    se la qualità diventasse troppo bassa per l'alta definizione.
* **Formato video**: **1080 (1920 × 1080)**, il formato dei dischi Blu-ray, oppure **720p (1280 × 720),
  sperimentale**. **Un solo lettore ha riprodotto in parte un disco 720p, solo a 50 immagini al secondo** (il
  disco è partito e il film è stato riprodotto; nient'altro è stato verificato): 23,976 e 59,94 **non sono
  ancora stati provati su un lettore**, quindi lascia 1080 per un disco da cui dipendi. Su un disco 720p i film e i menu sono in 1280 × 720 e progressivi, a 23,976, 50 o 59,94
  fotogrammi al secondo; non c'è il 1080i nativo (la scelta **Deinterlacciamento** del titolo funziona
  comunque), e un video viene copiato senza ricodifica solo se è già in 1280 × 720, progressivo, alla
  frequenza del disco (anche questo è sperimentale). Scegliere il formato cambia tre cose **in un solo
  passo** per **Ctrl+Z** (chiudi prima la finestra): il formato, la frequenza dei fotogrammi (portata alla
  frequenza della stessa cadenza nel nuovo formato: 25 diventa 50, 29,97 diventa 59,94, 23,976 resta
  com'è, e viceversa) e **ogni menu**, convertito alla dimensione del disco con i suoi elementi. La barra di
  stato dice che cosa è stato fatto.
* **Fotogrammi**: il numero di fotogrammi al secondo di tutto il disco. Su un disco 1080, **23,976** (la
  cadenza del cinema), **25** o **29,97**; su un disco 720p, **23,976**, **50** o **59,94**. L'elenco segue
  il formato video. Scegli la frequenza della maggior parte dei tuoi video: un video a un'altra frequenza
  viene convertito, il che ripete o salta dei fotogrammi, e le verifiche dicono quanti per ogni titolo (su
  un disco 720p, un video a 25 o 29,97 passa a 50 o 59,94, con ogni fotogramma due volte). Un'eccezione: un
  video 1080p a 50 o 59,94 di cui forzi la copia su un Blu-ray ([Video e titoli](05-videos-and-titles.md#riproduzione))
  non viene convertito. Sotto l'elenco,
  BDStyler indica la frequenza che si adatta ai tuoi video quando non è quella scelta (un video a 50 o 60
  fotogrammi al secondo conta come uno a 25 o 30), con un pulsante per usarla. BDStyler non cambia mai la
  frequenza da solo, tranne quando cambi il formato video del disco: allora prende la frequenza della
  stessa cadenza. Un disco a 25 o 29,97 viene scritto come 1080i, **riprodotto in parte su un solo lettore** (il disco è partito e il film è
  stato riprodotto; nient'altro è stato verificato): tieni 23,976 per un disco da cui dipendi, a meno che i tuoi video non siano a 25 o 30. La scelta è un
  passo per **Ctrl+Z** (chiudi prima la finestra). Un progetto che contiene una frequenza che BDStyler non
  può scrivere nel suo formato (24, per esempio, o 25 su un disco 720p) la mostra come **non supportato** e
  non si può compilare finché non ne scegli una dell'elenco. Vedi anche
  [la frequenza dei fotogrammi del disco](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) e
  [i dischi 720p](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental).
* **Sottotitoli**: l'aspetto di tutti i sottotitoli disegnati a partire da testo, a destra della finestra,
  con un'anteprima di un esempio di due righe che segue ogni scelta: la **Dimensione** (**Piccoli**,
  **Normali**, **Grandi**), il **Colore** (**Bianchi**, **Gialli**), il **Contorno** (**Sottile**,
  **Normale**, **Spesso**: lo spessore della linea nera intorno alle lettere) e il **Margine**
  (**Ridotto**, **Normale**, **Grande**: la distanza dal bordo inferiore dell'immagine, e dal bordo
  superiore per un sottotitolo messo lì; la linea tratteggiata dell'anteprima è l'area sicura dei titoli,
  entro la quale restano i sottotitoli con il carattere usuale: con un carattere tuo, scegli un margine
  più grande se i suoi accenti o le sue discendenti ne escono), e una casella, **Riquadro dietro il testo
  (sperimentale)**: un riquadro nero, opaco al 60 %, dietro ogni riga, che si vede nell'anteprima (il
  testo sale dello spessore interno del riquadro, così il riquadro resta al margine scelto, e le righe
  sono più strette del doppio di quello spessore, quindi un sottotitolo lungo può occupare una riga in
  più). L'elenco **Carattere** offre i caratteri installati sul tuo computer, dopo **Carattere
  predefinito** (il sans-serif usuale, che ogni disco precedente ha usato). Un carattere che il tuo
  computer non ha, perché il progetto è stato fatto su un altro, resta scelto nell'elenco come
  **assente**, e le verifiche dicono che i sottotitoli saranno disegnati con il carattere usuale; scegline
  un altro, oppure apri il progetto su un computer che lo ha (il progetto ne conserva il nome). Ogni
  scelta è un passo per **Ctrl+Z**. I sottotitoli copiati da un video Blu-ray, e i sottotitoli a immagini
  convertiti da un DVD o da una registrazione televisiva (sperimentale, dalla 1.5.0), mantengono il loro
  aspetto. Il contorno, il margine e il carattere non sono ancora stati provati su un lettore, e **il
  riquadro è sperimentale**: le sue immagini sono più grandi e il suo nero è una delle opacità parziali
  della tavolozza del flusso, due cose con cui nessun lettore è stato provato (le verifiche lo dicono
  quando è attivo). Con l'aspetto usuale, **Normale** e nessun riquadro, il disco è quello che ogni
  versione precedente ha fatto.
* **Bitrate AC-3**: quanto spazio occupa ogni audio che BDStyler **converte** in Dolby Digital (AC-3).
  **Automatico (192 / 448 kb/s)**, il valore predefinito, scrive ciò che BDStyler ha sempre scritto: 192
  kb/s per una traccia stereo e 448 kb/s per una traccia 5.1. Le altre voci, da **192 kb/s** a **640 kb/s**
  (il massimo che un Blu-ray consente), fissano il bitrate di ogni traccia convertita. Un bitrate più alto
  conserva più audio e toglie più spazio all'immagine; oltre i 448 kb/s non si guadagna nulla su una
  traccia stereo. Lo seguono solo le tracce convertite e il core AC-3 di un TrueHD mantenuto (640 kb/s in 5.1 in
  automatico): una traccia AC-3 copiata così com'è mantiene il suo bitrate, e la musica dei menu resta a 192 kb/s. L'indicatore delle dimensioni segue la scelta. È un
  passo per **Ctrl+Z** (chiudi prima la finestra). Per mantenere l'audio originale di una traccia invece di
  convertirlo, vedi [l'audio di una traccia](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale)
  (sperimentale).
* **Normalizza il volume (EBU R128, -23 LUFS)** (dalla 1.3.0): se l'hai selezionata, ogni audio che
  BDStyler **codifica** viene portato allo stesso livello, così passare da un titolo all'altro, o da un
  menu al suo film, non richiede di toccare il volume. BDStyler misura prima ogni audio, poi lo alza o lo
  abbassa di una quantità fissa, mai più di quanto basta perché i suoi picchi non vadano in clipping (una
  traccia che non può raggiungere il livello, o che non si può misurare, lo dice nel registro della
  compilazione, tra i suoi avvisi, una volta misurato l'audio: le verifiche che la precedono non possono
  saperlo). È **disattivata per impostazione predefinita**: un disco fatto senza di essa viene scritto
  esattamente come è sempre stato. Tre cose da sapere:
  * **Un audio che viene mantenuto così com'è non viene mai toccato**: una traccia DTS, TrueHD o LPCM mantenuta
    come originale, o una traccia Dolby Digital che hai scelto di mantenere, resta al suo livello, e le
    verifiche le nominano una per una.
  * **Una traccia Dolby Digital (AC-3) che sarebbe copiata viene codificata di nuovo**, con una piccola
    perdita di qualità, perché una copia non si può regolare. Le verifiche nominano ogni traccia, con il
    bitrate a cui viene codificata.
  * **La compilazione richiede più tempo**: ogni audio viene letto ancora una volta per essere misurato
    (circa 25 secondi per un'ora di stereo, 2,5 minuti per due ore di 5.1).

  Il livello è stato **verificato con una misura software** (il misuratore `ebur128` di ffmpeg, entro circa
  1 LU dall'obiettivo) e il risultato **non è ancora stato provato su un lettore**: fai prima un disco
  riscrivibile o una cartella, se ne dipendi. L'indicatore delle dimensioni e le verifiche seguono la
  scelta. È un passo per **Ctrl+Z** (chiudi prima la finestra). Vedi anche
  [il volume del disco](05-videos-and-titles.md#il-volume-del-disco).
* **Modalità bozza: codifica rapida, NON conforme (per prove)**: converte molto più in fretta, ma senza
  seguire le regole del Blu-ray. Utile per verificare rapidamente un progetto su un computer; **non
  masterizzare mai una bozza**: BDStyler non la propone per la masterizzazione.

Non serve aprire questa finestra per vedere che effetto hanno le impostazioni **Disco** e **Video** sulla
dimensione, né per cambiarle: l'**indicatore delle dimensioni** della barra degli strumenti mostra, mentre
modifichi, il massimo spazio che il disco può occupare, e il suo menu sceglie il disco e la qualità dei
video, nelle stesse impostazioni del progetto. Conta ogni video alla sua velocità massima, quindi è un
limite superiore, mai una promessa, e diventa ambra oltre il 90 % del disco ([L'indicatore delle
dimensioni](04-the-window.md#lindicatore-delle-dimensioni)). È disattivato mentre questa finestra è aperta.
L'indicatore conta anche l'audio al bitrate che avrà sul disco: scegli un **Bitrate AC-3** più alto, o
mantieni l'audio originale di una traccia DTS (non su un DVD, dove viene convertita), e il numero sale. Lo
spazio di una traccia DTS-HD Master Audio è stimato per eccesso (vedi
[l'audio di una traccia](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale)),
quindi l'indicatore può dire che un disco non entra quando invece entrerebbe.

## Dischi AVCHD su DVD (sperimentale)

Dalla 2.6.0, **Disco** può essere **DVD-5 AVCHD** o **DVD-9 AVCHD**: il disco è allora un disco **AVCHD**, in
alta definizione su un DVD, con le stesse immagini e gli stessi menu di un Blu-ray.

> [!WARNING]
> **Nessun disco AVCHD creato da BDStyler è stato provato su un lettore.** Serve un **lettore Blu-ray che
> legga i dischi AVCHD**: un lettore DVD non può riprodurlo. Le verifiche della finestra **Compila il disco**
> lo dicono, e il disco indicato in cima alla finestra è in ambra. Prova un disco così sul tuo lettore prima
> di contarci.

I menu, i menu dei capitoli, i menu a comparsa e i sottotitoli funzionano come su un Blu-ray, e il disco può
essere anche 720p. Le differenze:

* **Bitrate**: il video al massimo a 16 Mbit/s, e l'intero flusso (video, audio e sottotitoli) al massimo a
  18 Mbit/s. Un video che hai chiesto di copiare senza ricodificare viene invece convertito quando il suo
  bitrate medio, o il bitrate di picco che annuncia, supera i 16 Mbit/s, a meno che tu non
  [forzi la copia](05-videos-and-titles.md#riproduzione). Un
  [video dietro un menu](06-menus.md#un-video-dietro-un-menu) viene convertito al massimo a 8 Mbit/s (10 su un
  disco Blu-ray).
* **Audio**: AC-3 o LPCM, a 48 kHz. Una traccia DTS che hai chiesto di mantenere viene convertita in AC-3, un
  TrueHD viene scritto in LPCM (in AC-3 per un 7.1 a 24 bit, che l'LPCM non supporta), e una traccia LPCM a 96 o
  192 kHz viene scritta a 48 kHz; le verifiche lo dicono.
* **Spazio**: 4,7 GB su un DVD-5, 8,5 GB su un DVD-9. Al bitrate massimo, un DVD-5 contiene circa 35 minuti
  di video. **Adattato al disco** riempie il DVD.

La compilazione scrive la stessa cartella del disco (`BDMV` e `CERTIFICATE`) e lo stesso tipo di immagine ISO
(UDF 2.50) di un Blu-ray, con i file contrassegnati come AVCHD; i lettori software che usano libbluray lo
aprono. Per masterizzarlo, vedi [Un DVD](10-burning.md#un-dvd-sperimentale).

## Le verifiche

Prima che tu faccia clic su **Compila**, l'elenco **Verifiche** dice ciò che BDStyler ha trovato, riga
per riga:

* **✗**, in rosso: un **errore**. Il disco non si può creare finché non lo correggi. La riga dice che cosa
  e dove.
* **⚠**: un **avviso**. Il disco si può creare, ma qualcosa non sarà come forse ti aspetti: un video i cui
  fotogrammi al secondo vengono convertiti, una traccia audio che perde qualità, un pulsante nascosto, un
  menu con musica o con un video dietro, un menu a comparsa, una presentazione di foto o un pulsante
  **Riprendi la riproduzione** (tutti sperimentali), una dimensione superiore al 90 % del disco scelto (non è
  ancora stato masterizzato nessun disco riempito quasi al limite della capacità)…
* **✓**: una buona notizia, come il fatto che la dimensione stia nel disco scelto con spazio da vendere.

L'elenco dice anche come verranno convertiti i video e quanto spazio può occupare il disco, confrontato
con lo spazio libero sul tuo disco fisso.

Gli errori che più probabilmente incontrerai, e che cosa fare:

| Errore | Che cosa fare |
|---|---|
| Un titolo non ha video | riempi lo slot (**Aggiungi video…**, a destra di **Verifiche**, chiude la finestra e chiede i file), oppure fai clic su **Rimuovi gli slot vuoti** sopra i titoli |
| Un menu non ha nessun pulsante | aggiungi un pulsante: un menu di un disco ne ha bisogno di almeno uno |
| Un elemento esce dalla cornice del menu | rimettilo dentro la cornice del menu (la dimensione del disco) |
| Un menu non ha la dimensione del disco | fai clic su una parte vuota del menu, poi **Converti al formato del disco** nella scheda **Proprietà** (oppure cambia il formato video nella finestra Compila, che converte ogni menu) |
| Due pulsanti di un menu a comparsa si sovrappongono | allontanali: il formato dei dischi non lo permette |
| L'area di un pulsante, con il suo [testo separato](07-buttons.md#il-testo-separato-dallimmagine), si sovrappone a un altro pulsante | allontanali |
| Manca un file (video, sottotitoli, musica, video dietro un menu, foto di una presentazione) | rimettilo al suo posto, oppure sceglilo di nuovo |
| ffmpeg non viene trovato | vedi [Installare ffmpeg](02-installing.md#installare-ffmpeg) |

Il [riferimento delle verifiche](../../reference/checks.md) (in inglese) elenca ogni messaggio.

## Compilare

Fai clic su **Compila**. La parte **Avanzamento** mostra la percentuale, il passaggio in corso (la
conversione di ogni titolo, il disegno dei menu e dei sottotitoli, la scrittura del disco, la creazione
dell'immagine, la sua rilettura), il tempo trascorso e una stima del tempo rimanente. Il registro sotto
annota ogni passaggio. Su uno schermo piccolo, la finestra si apre senza superare lo schermo e, se lo
schermo non può contenere le impostazioni insieme all'avanzamento, le impostazioni vengono nascoste appena
inizia la compilazione, così l'avanzamento, il registro e i pulsanti restano in vista.

* La conversione dei video è la parte lunga: conta all'incirca la durata dei video, di più su un computer
  modesto o in alta qualità. Anche ogni menu con un [video dietro](06-menus.md#un-video-dietro-un-menu) viene
  convertito, in alcuni minuti: il registro dice *Codifica del menu con sfondo video «…» (qualche
  minuto)…*.
* Una [presentazione di foto](05-videos-and-titles.md#presentazioni-di-foto-sperimentale) (sperimentale,
  dalla 2.11.0) viene prima trasformata in un video (*Presentazione «…»: foto 3 su 40*, poi la sua musica),
  che viene poi convertito come gli altri. Questo richiede un po' di spazio per un file temporaneo nella
  cartella del disco. **Non provata su un lettore da salotto.**
* Puoi continuare a fare altro. BDStyler si rifiuta di chiudersi mentre compila. Se un'altra finestra è in
  primo piano quando la compilazione finisce, BDStyler richiama la tua attenzione (su Windows, il suo
  pulsante lampeggia nella barra delle applicazioni), a meno che la masterizzazione non parta da sola.
* **Annulla la compilazione** si ferma subito e cancella ciò che è stato scritto. Chiudere la finestra
  chiede prima una conferma.
* Quando un pulsante mostra una **miniatura video** (sperimentale, dalla 2.2.0), la prima cosa che viene fatta
  è prendere le immagini dai video: una piccola finestra, **Estrazione delle miniature…**, con un pulsante
  **Annulla**, mostra il lavoro e nel frattempo la finestra non si può chiudere. **Annulla** lì lo ferma
  prima che venga fatto qualsiasi cosa, e la finestra resta com'era. Un'immagine che non si può prendere (il
  video non c'è più, ffmpeg fallisce o non risponde) lascia il simbolo di riproduzione sul suo pulsante e
  viene detto nel registro. Poi il registro dice quante ne sono state prese: *Miniature video: 3 estratte, 1
  mantenuta con il simbolo di riproduzione.* Le immagini vengono prese prima delle ultime verifiche della
  compilazione, quindi una compilazione che viene rifiutata dopo le ha già prese. **Niente di tutto ciò è
  ancora stato provato su un lettore** ([Le miniature video](07-buttons.md#le-miniature-video)).
* Il registro dice anche che cosa hanno perso i **sottotitoli**, quando qualcosa è andato perso (e niente
  quando no). Una traccia con uno **sfasamento** (dalla 1.5.0) che sposta i sottotitoli prima dell'inizio
  del video, o alla sua fine o oltre, non li masterizza, e dice quanti: *3 sottotitoli spostati fuori dal
  video dallo sfasamento di -1500 ms: non masterizzati* per una traccia disegnata da un testo, *3
  schermate…* per una traccia PGS copiata dal video, *3 prima dell'inizio del video* per una traccia DVD o
  televisiva convertita. Le stesse frasi sono negli avvisi che la finestra mostra alla fine. I sottotitoli
  che non sono stati spinti fuori, e una traccia senza sfasamento, non aggiungono nulla.

Alla fine, la finestra indica **Completato.** e confronta la dimensione reale del disco con il disco
scelto: un disco troppo grande per uno strato (BD-25, DVD-5) viene segnalato, con il consiglio di
masterizzarlo su un disco a due strati (BD-50, DVD-9).

* **Apri la cartella** mostra la cartella del disco.
* **Diagnostica il disco** chiude questa finestra e verifica il disco (vedi sotto). Per masterizzarlo dopo,
  usa **File › Masterizza un'immagine ISO**.
* **Masterizza il disco…** masterizza l'immagine ISO (vedi [Masterizzare](10-burning.md)), su tutti i dischi
  che chiedi ([Masterizzare più copie](10-burning.md#masterizzare-più-copie)). Senza un'immagine ISO,
  masterizza invece la cartella del disco, tramite un'immagine temporanea che BDStyler scrive prima e
  cancella dopo ([Masterizzare una cartella](10-burning.md#masterizzare-una-cartella)).

Se qualcosa non va, la finestra indica **Non riuscito.** e il motivo, nel registro; non viene tenuto
niente di scritto a metà. Se è fallita solo l'immagine ISO, la cartella del disco viene conservata. Dopo un errore o un
annullamento, **Torna alle impostazioni** riapre la finestra con le stesse scelte; se la cartella del disco è
stata conservata, ne propone una libera accanto.

## Verificare il disco

La **diagnostica** rilegge un disco finito con verifiche proprie, che non dipendono dal codice che l'ha
scritto, e poi lo apre con **libbluray**, la libreria usata da molti lettori e da VLC (se il tuo ffprobe
la include). Falla prima di masterizzare: un minuto ora può salvare un disco.

* Dopo una compilazione: **Diagnostica il disco**, che confronta il disco con il progetto.
* Per qualsiasi cartella di un disco o immagine ISO: **File › Diagnostica un disco**. Scegli il disco con
  **Cartella…** o **Immagine ISO…**; seleziona **Confronta con il progetto aperto** per verificarlo rispetto
  al progetto che hai aperto. Poi fai clic su **Diagnostica**.

![La diagnostica di un disco: ciò che contiene, le verifiche dei giudici indipendenti e ciò che libbluray ne fa](../../images/it/diagnosis.webp)

Il rapporto dice ciò che il disco contiene (titoli, menu, tracce), ogni verifica fatta e il suo
risultato, ciò che libbluray ha trovato, e ciò che nessuna di queste verifiche può dimostrare: solo un
lettore può mostrare come si comporta un lettore. Leggere un disco pieno richiede qualche minuto; puoi
fermarlo. I nomi delle verifiche sono in inglese, qualunque sia la lingua di BDStyler; ogni verifica
non superata è preceduta da **Verifica non riuscita**.

Puoi anche diagnosticare un disco dopo averlo masterizzato: scegli l'unità del masterizzatore (come
`D:\`) con **Cartella…**.

## Provare il disco senza masterizzarlo

* **VLC** apre una cartella di un disco o un'immagine ISO: un modo rapido per vedere i video, sentire
  l'audio e vedere i sottotitoli. Non è una prova dei menu: VLC non gestisce tutti i tipi di menu Blu-ray.
* Su Windows, un doppio clic su un'immagine ISO la apre come un disco in un'unità, per vederne i file.

Avanti: [Masterizzare](10-burning.md).
