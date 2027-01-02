# 4. La finestra

![La finestra di BDStyler: in alto la barra del titolo e la barra degli strumenti, a sinistra i menu, i titoli e i livelli, al centro un menu in modifica e a destra le proprietà del pulsante selezionato](../../images/it/main-window.webp)

BDStyler ha una sola finestra, la stessa su Windows, Linux e macOS (una novità della versione 2.0, che
sostituisce le due interfacce della versione 1). Dall'alto in basso e da sinistra a destra, la finestra
contiene:

1. la **barra del titolo**: il nome del progetto e se è salvato, il pulsante **File**, salvare, annullare e
   ripetere, il selettore **Modifica** / **Simulazione** e la casella **Cerca un comando**;
2. la **barra degli strumenti**: aggiungere elementi, video e menu, disporre la selezione, vedere quanto può
   riempirsi il disco, compilare e masterizzare;
3. il riquadro **Menu e titoli**, a sinistra: i menu in miniatura, i titoli e l'**elenco dei livelli** del
   menu aperto;
4. l'**editor**, al centro: il menu su cui lavori, come lo mostrerà il televisore;
5. il riquadro **Proprietà**, a destra, con le sue quattro schede: **Proprietà**, **Titolo**,
   **Navigazione** e **Stile**;
6. la **barra di stato**, in basso: che cosa fare dopo, il pulsante **Visualizza** e lo zoom.

Anche i progetti, i modelli e i dischi hanno una vista propria, che occupa tutta la finestra: la
[vista File](#la-vista-file).

## La barra del titolo

* Il nome del progetto, con sotto **Salvato**, **Modifiche non salvate** o **Non ancora salvato**. In
  una finestra stretta quella riga non ci sta: resta il segno **Modificato** finché ci sono modifiche
  non salvate.
* **File** apre la [vista File](#la-vista-file).
* **Salva** (l'icona del dischetto, **Ctrl+S**), **Annulla** (**Ctrl+Z**) e **Ripeti** (**Ctrl+Y**;
  **Ctrl+Maiusc+Z** su Linux e su un Mac).
* **Modifica** e **Simulazione**: provare il disco sullo schermo, poi tornare alla modifica (**F5**; vedi
  [Provare il disco sullo schermo](08-trying-the-disc.md)).
* **Cerca un comando** (**Alt+Q**, **⌥Q** su un Mac): digita qualche lettera di ciò che vuoi fare
  («masterizza», «tavolozza», «griglia») e premi **Invio**. Così si trova quasi ogni comando di BDStyler, e
  l'elenco mostra le scorciatoie da tastiera.

Su Windows, BDStyler disegna da sé questa barra, con i pulsanti che riducono a icona, ingrandiscono e
chiudono la finestra: per spostare la finestra, trascina una parte vuota della barra. Se preferisci la barra
del titolo di Windows, spunta **Usa la barra del titolo del sistema** in **File › Preferenze**, poi riavvia
BDStyler. Su Linux e macOS, la barra del titolo del sistema sta sopra questa. Dove il sistema disegna la sua
barra del titolo (su Linux e macOS, o su Windows con quella casella spuntata), mostra il nome del progetto
(e l'icona, tranne su un Mac), e la barra di BDStyler non li ripete. Su un Mac, i comandi sono anche nella barra dei menu in cima
allo schermo.

## La barra degli strumenti

| Gruppo | Comandi |
|---|---|
| **Aggiungi** | **Testo**, **Immagine**, **Forma** (scegline una nell'elenco), **Pulsante** |
| **Media & menu** | **Aggiungi video**, **Nuovo menu** |
| **Organizza** | **Allinea** (un elenco di allineamenti e di distribuzioni uniformi), **Primo piano**, **Secondo piano**, **Avanti**, **Indietro** (l'[ordine di sovrapposizione](06-menus.md#impilare) degli elementi), **Raggruppa**, **Separa** |

A destra ci sono l'[indicatore delle dimensioni](#lindicatore-delle-dimensioni), **Compila**
(**Ctrl+Maiusc+B**) e **Masterizza**, che propone di masterizzare un'immagine ISO o una cartella del disco
([Masterizzare](10-burning.md)). Passa il mouse su un pulsante per leggerne il nome e la scorciatoia. In una
finestra stretta, i pulsanti conservano solo l'icona e i comandi di **Organizza** si raccolgono in un solo
pulsante; l'indicatore resta.

## Il riquadro Menu e titoli

Il riquadro di sinistra ha tre parti, una sotto l'altra; trascina la linea tra due di esse per dare più
spazio a una.

* **Menu**: ogni menu in una piccola immagine numerata, il menu principale con una ★ nell'angolo della sua immagine. Fai
  clic su uno per aprirlo nell'editor; il pulsante **+**, o la miniatura tratteggiata **Nuovo menu**, ne
  aggiunge uno. Trascinane uno in un altro punto per [cambiare l'ordine dei menu](06-menus.md#gestire-i-menu).
  Fai clic destro su un menu per aprirlo, rinominarlo, duplicarlo, spostarlo o eliminarlo, o per
  impostarlo come menu principale.
* **Titoli & video**: una riga per titolo, con un pallino colorato (spiegato in
  [Video e titoli](05-videos-and-titles.md#lanalisi-di-un-video)), qualche parola quando il suo video è da
  convertire, in copia forzata o inutilizzabile, la sua durata e il suo numero di capitoli; il titolo che
  avvia il disco dice anche **avvia il disco** ([Riproduzione](05-videos-and-titles.md#riproduzione)), e
  quello che ha un [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa) dice **menu a comparsa**, con
  un piccolo segno di menu a fine riga; in uno slot senza video c'è scritto **(da scegliere)**, e un titolo
  che mostra delle foto dice **presentazione**. Una riga
  troppo stretta per tutte le sue parole tralascia quelle che già dicono i segni alla fine o la forma del suo
  punto. Fai clic su un titolo per vedere a destra la scheda
  **Titolo**; fai doppio clic su uno slot per sceglierne il video; fai clic destro su un titolo per i suoi
  comandi (scegliere il video, o le foto per uno slot, analizzarlo di nuovo, rinominarlo, eliminarlo,
  riprodurlo all'avvio del disco, creare, modificare o rimuovere il suo menu a comparsa). Sopra l'elenco, un
  pulsante aggiunge video e un altro [uno slot vuoto](05-videos-and-titles.md#aggiungere-uno-slot-vuoto); un
  clic destro sull'intestazione dell'elenco permette di aggiungere una
  [presentazione di foto](05-videos-and-titles.md#presentazioni-di-foto-sperimentale) (sperimentale).
* **Livelli**: una riga per ogni elemento del menu aperto, quello davanti in alto, con un occhio per
  nasconderlo e un lucchetto per proteggerlo, poi una riga per lo **Sfondo** del menu. Il pulsante a forma
  di imbuto filtra le righe. La [sezione Livelli dei menu](06-menus.md#livelli) dice tutto in proposito.

Il pulsante **Visualizza** della barra di stato mostra o nasconde l'intero riquadro (**Riquadro dei menu e
dei titoli**) o solo i livelli (**Riquadro dei livelli**).

## L'editor

Il menu viene mostrato alla dimensione di un menu Blu-ray, 1920 × 1080 pixel (1280 × 720 su un disco 720p,
un formato sperimentale), ridotto o ingrandito per
stare nella finestra: lo zoom cambia la vista, mai il menu. Fai clic su un elemento per selezionarlo;
**Ctrl**+clic o **Maiusc**+clic ne seleziona più di uno; trascina da una parte vuota del menu, o da un
elemento bloccato, per selezionare gli elementi di un rettangolo. Un clic destro apre i comandi che si
applicano a ciò che c'è sotto il mouse. [I menu](06-menus.md) spiegano tutto ciò che puoi fare qui. Puoi anche
trascinare dei file dal tuo gestore di file nella finestra: i video diventano titoli, e un'immagine rilasciata
sul menu diventa un'immagine del menu.

## Il riquadro Proprietà

Il riquadro di destra mostra ciò su cui stai lavorando, in quattro schede:

* **Proprietà**: l'elemento selezionato (il suo testo o la sua etichetta, la sua posizione e le sue
  dimensioni, ciò che fa un pulsante); con più elementi selezionati, la
  [posizione e le dimensioni della selezione](06-menus.md#ridimensionare-più-elementi-insieme); se non c'è
  niente di selezionato, il menu stesso: il suo nome, lo sfondo e la musica, e una breve sezione
  **Informazioni**.
* **Titolo**: il titolo selezionato nel riquadro di sinistra
  ([Video e titoli](05-videos-and-titles.md#la-scheda-titolo)).
* **Navigazione**: dove portano le frecce del telecomando dal pulsante selezionato
  ([I pulsanti](07-buttons.md#passare-da-un-pulsante-allaltro-la-navigazione)).
* **Stile**: i caratteri, i colori e i contorni, e l'aspetto di un pulsante; con più elementi selezionati,
  [quelli di tutti insieme](06-menus.md#lo-stile-di-più-elementi-insieme); se non c'è niente di selezionato,
  i colori del progetto.

Ogni scheda è fatta di sezioni: fai clic sull'intestazione di una per ripiegarla, e di nuovo per aprirla.
Un clic su un titolo nel riquadro di sinistra apre la scheda **Titolo**; selezionando un elemento del menu
tornano le sue **Proprietà**.

La rotella del mouse fa scorrere una scheda e non cambia gli elenchi, i campi numerici né i cursori su
cui passa. Per cambiare un valore con la rotella, fai prima clic sul suo controllo.

La sezione **Informazioni** di un menu dice anche se il disco si può creare: **Verifica Blu-ray: tutto
pronto** o **Verifica Blu-ray: da correggere**, e **Dettagli ›** elenca che cosa correggere e gli avvisi.
Finché il progetto non ha nessun titolo, dice soltanto **Verifica Blu-ray: nessun titolo per ora**.

## La barra di stato

A sinistra, ciò che il disco aspetta ancora (per esempio **1 slot video da riempire • Trascina e rilascia i
tuoi video**, e più nulla quando ogni video è al suo posto), sostituito per un momento dai messaggi: ciò che
un comando ha appena fatto, o ciò che un tasto ha fatto nella simulazione. Più a destra, quale menu è aperto
quando ce n'è più di uno (**Menu 1 di 2**, o **Menu a comparsa di «Film»**), quanti elementi sono
selezionati e dove si trova il mouse sul menu. Poi il
pulsante **Visualizza** e lo zoom (**−**, un cursore, **+**, la percentuale e il pulsante che adatta il menu
alla finestra, **Ctrl+0**).

**Visualizza** apre le opzioni dell'editor:

* **Griglia** (**Ctrl+'**), **Magnetismo**, **Zone di sicurezza**, **Collegamenti di navigazione**,
  **Numeri dei pulsanti**, **Righelli e guide** (**Ctrl+R**), **Cancella guide** e **Passo della griglia**:
  aiuti per collocare gli elementi, mai masterizzati
  ([I menu](06-menus.md#griglia-magnetismo-e-zone-di-sicurezza));
* **Stato normale**, **Stato selezionato**, **Stato attivato**: mostrano tutti i pulsanti del menu in
  quello stato;
* **100%** (**Ctrl+1**): il menu a grandezza intera;
* **Riquadro dei menu e dei titoli**, **Riquadro dei livelli**, **Riquadro delle proprietà**: li mostrano o
  li nascondono;
* **Colore principale**: il colore delle finestre di BDStyler (mai del tuo disco);
* **Aspetto**: scuro, chiaro o quello del sistema.

## L'indicatore delle dimensioni

L'**indicatore delle dimensioni**, nella barra degli strumenti, ti dice mentre lavori quanto può riempirsi
il disco, senza aprire la finestra **Compila il disco**. Si legge per esempio **Disco: BD-25 (1080p)** e, a
destra, **≤ 18,4 GB / 25,0 GB**, sopra una barra: su un BD-25, con il video in 1080p (o in un altro formato
del disco), il disco può occupare *fino a* 18,4 GB dei suoi 25 GB. Segue ciò che fai un attimo dopo
l'ultima modifica: aggiungere o eliminare un titolo, analizzare un video, scegliere una musica o un video per
un menu, cambiarne la [durata](06-menus.md#la-durata-di-un-menu), cambiare il disco o il video.

* **La dimensione è un limite superiore, mai una promessa.** Prima che i video vengano convertiti,
  BDStyler non può sapere quanto spazio occuperanno. Con **Qualità standard** e **Alta qualità** conta ogni
  film alla velocità più alta che il Blu-ray consente (40 Mbit/s; 16 Mbit/s per un
  [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale)); il disco reale di solito è molto
  più piccolo. Il prezzo di tanta prudenza: circa 75 minuti di video si leggono già come più di quanto un
  BD-25 *possa* contenere (circa 35 minuti come più di quanto possa contenere un DVD-5). Per questo il testo
  dice **≤** e la barra è **tratteggiata**. Un menu con un [video dietro](06-menus.md#un-video-dietro-un-menu)
  è contato per il massimo che il suo clip può occupare. Con **Adattato al disco**, i video vengono convertiti
  alla velocità media calcolata per riempire il disco: la dimensione mostrata è quella del disco così
  calcolato, e la barra è piena.
* **Il colore** della barra dice quanta parte del disco si occupa. Il **colore principale** di BDStyler
  (blu, se non ne hai scelto un altro): fino al 90 % del suo spazio. **Ambra**: oltre il 90 %
  — non è ancora stato masterizzato nessun disco riempito quasi al limite della capacità (vedi
  [Compatibilità e limiti](../../advanced-guide/10-compatibility-and-limits.md#burning)), quindi tieni un
  po' di margine —, oppure più di quanto contiene il disco scelto ma meno di quanto conterrebbe un disco a
  due strati dello stesso tipo (BD-50, DVD-9). **Rosso**: nemmeno quel disco a due strati potrebbe
  contenerlo. Un video adattato a un disco che riempie occupa circa il 97 % del disco, quindi appare ambra.
* **—** al posto della dimensione, con una barra vuota: BDStyler non ha ancora un numero. Passa il mouse
  sull'indicatore per vedere perché: un titolo non è stato analizzato (**Analizza di nuovo**), la durata
  della musica di un menu non è nota, oppure il progetto non si può ancora compilare (un titolo senza
  video, un menu senza pulsanti…): il suggerimento dà il primo problema.
* **Il suggerimento** dice tutto questo a parole: la dimensione, come verranno convertiti i video, che cosa
  darebbe **Adattato al disco** quando la dimensione può essere troppa (la sua velocità media), un avviso
  quando quella velocità è troppo bassa per l'alta definizione, e la cautela su un disco quasi pieno. Le
  prime righe sono quelle delle **Verifiche** della finestra **Compila il disco** ([Creare il
  disco](09-making-the-disc.md#le-verifiche)).

**Fai clic sull'indicatore** per scegliere il **Tipo di disco** (**BD-25**, **BD-50** o, dalla 2.6.0,
**DVD-5 AVCHD** e **DVD-9 AVCHD**, [dischi sperimentali su
DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale)) e la **Qualità del video**
(**Qualità standard**, **Alta qualità** o **Adattato al disco**) senza aprire la finestra: il numero cambia
subito. Ogni scelta è un passo che **Annulla** ripristina. L'indicatore è disattivato, con il motivo nel
suggerimento, mentre la finestra **Compila il disco** è aperta: chiudi la finestra per cambiare il disco.

L'indicatore conta un disco come verrà realmente scritto, non come uno in **Modalità bozza**.

## La vista File

**File**, nella barra del titolo, apre la **vista File**, che occupa tutta la finestra; la freccia in alto a
sinistra, o **Esc**, riporta al progetto. BDStyler si apre sulla pagina **Home** della vista File quando si
avvia senza un progetto da aprire. L'elenco a sinistra contiene:

* **Home**: i primi modelli, per iniziare un nuovo progetto con un clic, e i tuoi progetti recenti.
* **Nuovo** (**Ctrl+N**): tutti i modelli, con ciò che contengono e le loro combinazioni di colori; scegline
  uno, poi fai clic su **Crea il progetto**. La casella in alto cerca tra i modelli. Se il progetto aperto
  ha dei video (o slot da riempire), **Applica al progetto aperto** gli dà invece i menu del modello scelto
  ([come](06-menus.md#dare-al-tuo-progetto-i-menu-di-un-modello)). **Importa un modello…** aggiunge un
  modello che qualcuno ti ha dato (un file `.bdtemplate`); qui si possono anche esportare, rinominare ed
  eliminare i tuoi modelli.
* **Apri**: **Apri un progetto…**, **Importa un progetto di DVDStyler…** (sperimentale,
  [più sotto](#importare-un-progetto-di-dvdstyler-sperimentale)) e i tuoi progetti recenti (dieci al
  massimo).
* sotto **Progetto & disco**: **Informazioni** (il progetto aperto e il disco che produrrà: percorso,
  stato, tipo di disco, nome del volume, ciò che il disco riproduce per primo (**All'avvio del disco**: il
  menu principale, o un titolo), menu, titoli…, e **Apri la cartella del progetto**), **Salva**,
  **Salva con nome** e **Salva come modello**;
* sotto **Disco**: **Compila il disco**, **Masterizza un'immagine ISO**, **Masterizza una cartella del
  disco** e **Diagnostica un disco**.
* in basso: **Preferenze**, **Aiuto** (la versione di BDStyler e i collegamenti di aiuto: vedi
  [Ottenere aiuto](11-troubleshooting.md#ottenere-aiuto)) ed **Esci**.

Il [riferimento dei comandi](../../reference/commands.md) (in inglese) elenca ogni comando con la sua
posizione e la sua scorciatoia.

## Importare un progetto di DVDStyler (sperimentale)

Se hai creato un DVD con **DVDStyler**, BDStyler può avviare un disco Blu-ray a partire dal suo progetto, un
file `.dvds` (una novità della 2.11.0, solo su computer). È **sperimentale: mai provato con un progetto creato
da DVDStyler stesso**, e nessun disco creato in questo modo è stato provato su un lettore da salotto.

1. Fai clic su **File**, poi **Apri**, poi **Importa un progetto di DVDStyler…** (anche nella ricerca dei
   comandi e, su un Mac, nel menu **File**). BDStyler chiede prima che cosa fare delle modifiche del progetto
   aperto.
2. Scegli il file `.dvds`. BDStyler cerca ogni file dove dice il progetto, poi accanto al file `.dvds`; per
   quelli che non trova, propone **Cerca in una cartella…** o **Apri senza di essi**.
3. Analizza i video, poi apre il risultato come un nuovo progetto. **Salvalo**: il file `.dvds` non viene
   mai modificato.
4. Una finestra elenca ciò che non è stato possibile convertire così com'era. Leggila, poi controlla i menu,
   i pulsanti e le [frecce tra di essi](07-buttons.md#passare-da-un-pulsante-allaltro-la-navigazione) prima
   di masterizzare.

Vengono convertiti i video e i loro capitoli, i file di sottotitoli (SRT, ASS, SSA, WebVTT), i menu con lo
sfondo, la musica, i testi, le forme, le immagini e i pulsanti, e ciò che fanno i pulsanti. Tra ciò che non
viene convertito: le presentazioni di foto, i tagli e le dissolvenze dei video, gli script e le impostazioni
di codifica del DVD. Dettagli:
[files and settings](../../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental)
(in inglese).

Avanti: [Video e titoli](05-videos-and-titles.md).
