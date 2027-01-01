# 11. Quando qualcosa non va

Cerca il tuo problema qui sotto. Se non c'è, o se la soluzione non aiuta, vedi
[Ottenere aiuto](#ottenere-aiuto) alla fine.

## Installare e avviare

### Windows non lascia avviare BDStyler

* «Windows ha protetto il PC»: fai clic su **Ulteriori informazioni** e poi su **Esegui comunque** (vedi
  [Installare BDStyler](02-installing.md#windows)).
* Il Controllo intelligente delle app rifiuta i programmi non firmati senza eccezioni: allora BDStyler può
  funzionare solo dal suo codice sorgente.

### macOS dice «Apple non è in grado di verificare…»

Apri **Impostazioni di Sistema › Privacy e sicurezza** e fai clic su **Apri comunque** accanto al
messaggio che riguarda BDStyler, una volta.

### ffmpeg non viene trovato, o non ha libx264

I video mostrano **? non analizzato** (un pallino grigio nel riquadro di sinistra) e la finestra **Compila
il disco** dice che ffmpeg non viene trovato. Installa ffmpeg, poi indica la sua cartella in **File ›
Preferenze** e fai clic su **Verifica**: le due righe devono iniziare con ✓, e quella di ffmpeg deve dire
**con libx264**. Vedi [Installare ffmpeg](02-installing.md#installare-ffmpeg). Poi seleziona ogni titolo e
fai clic su **Analizza di nuovo** nella scheda **Titolo**.

Prima della versione 2.1.3 (e, nelle serie precedenti, prima delle versioni 2.0.5, 1.6.6, 1.5.7 e 1.4.11),
BDStyler non riesce a usare l'ffmpeg della maggior parte dei sistemi Linux
recenti, anche se è installato (**✗ ffmpeg: non riuscito**, con il codice 1 o 127).

### L'interfaccia è in un'altra lingua

**File › Preferenze › Lingua dell'interfaccia** e riavvia BDStyler.

### Un riquadro è sparito

Fai clic su **Visualizza**, in basso nella finestra, e spunta **Riquadro dei menu e dei titoli**,
**Riquadro dei livelli** o **Riquadro delle proprietà**.

## Video e progetti

### Un video non è stato analizzato

Il titolo mostra **? non analizzato** (un pallino grigio): ffprobe non è riuscito a leggere il file, oppure
ffmpeg non viene trovato o non si avvia. La barra di stato ne ha indicato il motivo quando il video è stato
aggiunto. Se nessuno dei tuoi video è analizzato, la causa è quasi sempre ffmpeg: vedi
[sopra](#ffmpeg-non-viene-trovato-o-non-ha-libx264). Se invece gli altri video sono analizzati, verifica che
questo file si apra in un lettore video come VLC. Se si apre, salvalo di nuovo con un convertitore video
(MP4 con video H.264 è la scelta più sicura) e poi scegli il file convertito con **Sostituisci il video…**
(nella scheda **Titolo**, o con un clic destro sul titolo). Se non si apre, il file è danneggiato.

### Un video non ha una traccia video

Il titolo mostra **✗ nessuna traccia video** (un pallino rosso): il file contiene solo audio, o nessuna
immagine che BDStyler possa usare. Scegli un altro file con **Sostituisci il video…**.

### Un video è segnato con ↻ (da convertire)

È normale (un pallino ambra nel riquadro di sinistra): il video verrà convertito nel formato Blu-ray
durante la creazione del disco. Non c'è niente da fare.

### Mancano dei file all'apertura di un progetto

Un progetto ricorda dove sono i suoi video, le immagini, i sottotitoli e la musica. Se li hai spostati o
rinominati, o hai aperto il progetto su un altro computer, BDStyler li elenca in **File mancanti** e offre
**Cerca in una cartella…**: scegli la cartella in cui si trovano ora, e BDStyler li ritrova per nome.
Tieni i tuoi file nella cartella del progetto (o in cartelle al suo interno) per spostare tutto insieme.

### I movimenti sono a scatti sul disco

Un video registrato a 25, 30, 50 o 60 fotogrammi al secondo viene convertito alla frequenza dei
fotogrammi del disco (23,976 a meno che tu non ne abbia scelta un'altra), il che ripete o salta dei
fotogrammi. Le verifiche della finestra **Compila il disco** lo segnalano per ogni titolo, con quanti
fotogrammi si perdono. Su un disco a 23,976 un video a 25 fotogrammi al secondo ne perde uno al secondo e
uno a 30 ne perde sei; un video a 59,94 o 60 su un disco a 25 perde fotogrammi in modo irregolare, cosa
che si vede come uno scatto in una panoramica. Un video a 24 su un disco a 23,976, o a 30 su un disco a
29,97, perde un fotogramma ogni 40 secondi circa, cosa che nessuno vede. Se la maggior parte dei tuoi
video è a 25 o 30 fotogrammi al secondo, apri quella finestra e scegli **Fotogrammi** 25 o 29,97 (la
finestra propone la frequenza che si adatta ai tuoi video): vengono allora riprodotti come sono stati
registrati. Vedi [Creare il disco](09-making-the-disc.md#codifica) e
[Video e titoli](05-videos-and-titles.md#buono-a-sapersi).

## Creare il disco

### Il pulsante Compila resta grigio

Una riga segnata con ✗ nelle **Verifiche** blocca il disco: leggila e correggi ciò che dice. Le più
frequenti sono elencate in [Creare il disco](09-making-the-disc.md#le-verifiche).

### Il disco è troppo grande

Le verifiche, o la fine della compilazione, dicono che il disco occupa più di quanto stia nel disco
scelto.

* Scegli **BD-50** in **Disco**, se hai dischi da 50 GB (per un disco su DVD, **DVD-9 AVCHD**, se hai dischi
  DVD+R DL).
* Oppure scegli **Video: Adattato al disco**: la qualità si adatta per riempire il disco, senza superarlo.
* Oppure togli un titolo, o dividi i titoli su due dischi (due progetti).
* Anche i menu con musica o con un [video dietro](06-menus.md#un-video-dietro-un-menu) occupano spazio:
  scegli una [**Durata del menu**](06-menus.md#la-durata-di-un-menu) più breve, oppure uno sfondo fisso invece
  di un video.

### Non c'è abbastanza spazio libero

La cartella del disco e l'immagine ISO occupano ciascuna la dimensione del disco, più lo spazio di cui
BDStyler ha bisogno mentre lavora. Libera spazio sul tuo disco fisso, oppure scegli una **Cartella del
disco** e un'**Immagine ISO** su un altro disco.

### La compilazione non è riuscita

Il registro della finestra dice che cosa non ha funzionato. Le cause comuni: il disco fisso è pieno, un
file video è stato spostato o si trova su un disco che è stato scollegato, oppure ffmpeg si è fermato su
un file danneggiato. Correggi la causa e compila di nuovo. Altrimenti, conserva il registro e
[chiedi aiuto](#ottenere-aiuto).

## Masterizzare

### Il masterizzatore non viene trovato

* Verifica che sia collegato e acceso (alcuni masterizzatori USB hanno bisogno del loro alimentatore) e
  fai clic su **Aggiorna**.
* Chiudi gli altri programmi che potrebbero usarlo (un lettore, un altro programma di masterizzazione).
* Su Windows, verifica che il masterizzatore compaia in Esplora file.

### Il masterizzatore rifiuta il disco

La riga **Disco** della finestra **Masterizza il disco** ne dice il motivo:

* **Il disco nel masterizzatore è già masterizzato: serve un disco vergine o riscrivibile.**, oppure
  **Il BD-R nel masterizzatore è già stato masterizzato: serve un disco vergine o riscrivibile.** (il tipo di
  disco può essere un altro): inserisci un disco vergine, o uno riscrivibile (BD-RE, DVD±RW), che BDStyler
  cancella dopo avertelo chiesto.
* **Il disco nel masterizzatore è un DVD-R DL, che BDStyler non masterizza: usa un DVD+R DL.**
* **Il disco nel masterizzatore è un CD-R: BDStyler masterizza BD-R, BD-RE, DVD±R e DVD±RW.** (o un altro
  tipo di disco): inserisci uno di quelli.
* **Il disco nel masterizzatore non è né un BD né un DVD registrabile.**
* **Questo masterizzatore non masterizza i dischi Blu-ray: gli serve un DVD vergine o riscrivibile.**: un
  masterizzatore DVD masterizza solo un [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale).
  Per un Blu-ray usa un masterizzatore Blu-ray.
* **Questa unità non masterizza né i dischi Blu-ray né i DVD.**: usa un'altra unità.
* **L'immagine (…) non entra nel disco (…).**: inserisci un disco più grande (l'immagine di un DVD-9 richiede
  un DVD+R DL), oppure crea un disco più piccolo.

### La masterizzazione non è riuscita

* Prova un altro disco, meglio di un'altra marca. Annota il messaggio del registro.
* Lascia la velocità su **Automatica** (2× al massimo su un Blu-ray, 4× su un DVD).
* Collega il masterizzatore direttamente al computer, con il suo alimentatore.
* Un disco scrivibile una sola volta (BD-R, DVD±R) la cui scrittura era iniziata è perso; uno riscrivibile
  (BD-RE, DVD±RW) si può rimasterizzare. Il messaggio dice che ne è del disco: **Il disco può essere
  masterizzato di nuovo.**, **Il disco è inutilizzabile.** o **Il disco non è stato toccato.**; su un DVD-R è
  possibile anche **La traccia era riservata: il disco potrebbe essere inutilizzabile.**
* Prova **Strumento del sistema…**, o un altro programma di masterizzazione, con la stessa immagine ISO:
  se non riesce nemmeno così, la causa è il disco o il masterizzatore.

### «Il disco è masterizzato, ma … non è stato verificato»

Il masterizzatore non ha riletto il disco dopo la masterizzazione. Estrai il disco, rimettilo e fai clic su
**Verifica un disco** nella finestra **Masterizza il disco** (con l'immagine ISO che è stata masterizzata):
così saprai se il disco è a posto ([Verificare un disco](10-burning.md#verificare-un-disco)).

### «Il disco nel masterizzatore non è stato cambiato»

Mentre masterizza più copie, BDStyler aspetta un disco diverso da quello appena masterizzato
([Come BDStyler capisce che hai cambiato il disco](10-burning.md#come-bdstyler-capisce-che-hai-cambiato-il-disco)).
Apri il cassetto, estrai il disco masterizzato, inserisci il successivo e chiudi il cassetto.

## Riprodurre il disco

### Il lettore non legge affatto il disco

* Verifica il disco: **File › Diagnostica un disco**, scegliendo l'unità del masterizzatore con
  **Cartella…**.
* Prova il disco su un altro lettore, o su un computer.
* Alcuni lettori non leggono i BD-R «LTH», o i BD-RE: prova un BD-R normale.
* Un [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale) richiede un lettore Blu-ray che
  legga i dischi AVCHD; un lettore DVD non può riprodurlo, e nessun lettore è ancora stato provato con un
  disco simile. L'immagine di un disco Blu-ray masterizzata su un DVD non è un disco AVCHD: compila un
  progetto il cui disco è un DVD-5 o un DVD-9.
* Pulisci il disco e verifica che il lettore sia aggiornato (il suo produttore offre aggiornamenti).

### Il menu compare senza pulsanti

I dischi creati da BDStyler prima della versione 0.11.0 non disegnavano i pulsanti su alcuni lettori:
compila di nuovo il progetto con una versione attuale. Se un disco creato da BDStyler 1.0 o successivo fa
questo, per favore segnalalo.

### La lingua o i sottotitoli sono sbagliati

Un pulsante di menu sceglie una traccia in base al suo **numero**, a meno che non sia impostato per scegliere
[per lingua](07-buttons.md#scegliere-per-lingua). Con un numero, verifica nella scheda **Titolo** di ogni
titolo che le tracce siano nello stesso ordine in tutti
([di più](07-buttons.md#la-lingua-scelta-viene-ricordata)). Con una lingua, ogni titolo riproduce la sua prima
traccia in quella lingua: controlla la lingua e l'ordine delle sue tracce.

### Il tasto Pop-up non fa niente

I menu a comparsa sono sperimentali. Che cosa controllare è nelle
[domande](13-glossary-and-faq.md#il-tasto-pop-up-non-fa-niente-sul-mio-lettore).

### Lo schermo diventa nero quando la musica di un menu ricomincia

La musica dei menu è sperimentale (vedi [I menu](06-menus.md#la-musica)). Togli la musica dal menu se il
tuo lettore fa questo, e segnalalo. Un menu con musica, o con un video dietro, ricomincia quando finisce il
suo clip: una [**Durata del menu**](06-menus.md#la-durata-di-un-menu) più lunga, come **Automatica (≥ 5 min)**,
fa sì che succeda meno spesso.

## Quando BDStyler si ferma

### BDStyler si è chiuso all'improvviso, o il computer si è spento

Riavvia BDStyler. Se un progetto aveva modifiche non salvate, BDStyler offre la copia che aveva salvato a
parte (**Recupero di progetti**):

* **Recupera** riapre il progetto com'era, segnato come modificato, senza toccare il suo file: salvalo
  per conservarlo.
* **Elimina la copia** vi rinuncia.
* **Più tardi** lo chiede di nuovo al prossimo avvio.

### «Errore imprevisto»

Una finestra ti dice che qualcosa è andato storto dentro BDStyler. Di solito puoi continuare a lavorare;
salva il tuo progetto con un altro nome per sicurezza. **Copia i dettagli** mette i dettagli tecnici negli
appunti, per un rapporto; **Segnala il problema…** apre la pagina in cui si segnalano i problemi; **Apri
la cartella del registro** mostra il registro.

## Ottenere aiuto

**File › Aiuto** mostra la versione di BDStyler e riunisce:

* **Documentazione online** (**F1**, o **Cmd+?** su un Mac): questa guida sul
  [sito web di BDStyler](https://pprriieeuurr.github.io/BDStyler/it/docs/), con una casella di ricerca, nella
  lingua dell'interfaccia. Fino alla versione 2.1.1 si apre invece la pagina di BDStyler su GitHub, che porta
  anch'essa a questa guida.
* **Ultima versione online**: la pagina della versione più recente. Confrontala con la tua versione: il tuo
  problema potrebbe essere già risolto.
* **Segnala un problema…**: la pagina in cui si segnalano i problemi, con un modulo da compilare. Serve un
  account GitHub gratuito.
* **Apri la cartella del registro**: la cartella del registro, `bdstyler.log` (ciò che BDStyler ha fatto: i
  progetti aperti e salvati, i passaggi di ogni compilazione, ogni errore imprevisto) e `crash.log` (ciò
  che si è potuto dire quando BDStyler si è fermato del tutto).

Un rapporto utile dice:

1. che cosa hai fatto, che cosa ti aspettavi e che cosa è successo invece;
2. la versione di BDStyler (**File › Aiuto**) e il tuo sistema;
3. per un disco che un lettore rifiuta: la marca e il modello del lettore, e ciò che **File › Diagnostica
   un disco** dice del disco;
4. il registro, se aiuta.

I rapporti si scrivono in inglese, ma un rapporto in italiano è meglio di nessun rapporto.

> [!NOTE]
> Il registro resta sul tuo computer: BDStyler non invia mai niente. Contiene i nomi dei tuoi file e delle
> tue cartelle: leggilo prima di allegarlo a un rapporto.

Avanti: [BDStyler su Android](12-android.md).
