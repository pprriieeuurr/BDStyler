# 9. Creare il disco

**Compila** trasforma il progetto in un vero disco, sul tuo disco fisso: i video vengono convertiti nel
formato Blu-ray, vengono disegnati i menu e i sottotitoli, e vengono scritti i file del disco, che poi
vengono riuniti in un'immagine ISO pronta da masterizzare. Non viene ancora masterizzato niente.

Apri la finestra **Compila il disco** con **Home › Compila**, **Disco › Compila** o **Ctrl+Maiusc+B**.
Prima salva il progetto: BDStyler salva una copia delle tue modifiche prima di compilare, ma un progetto
salvato è più sicuro.

![La finestra Compila il disco una volta scritto il disco: le verifiche, il registro e i pulsanti che aprono la cartella, diagnosticano o masterizzano il disco](../../images/compile-dialog.png)

## Output

* **Cartella del disco**: la cartella in cui viene scritto il disco. Deve essere vuota o non esistere
  ancora; BDStyler propone un nome libero accanto al progetto. Conterrà due cartelle, `BDMV` e
  `CERTIFICATE`: il disco, esattamente come verrà masterizzato.
* **Crea anche un'immagine ISO (UDF 2.50, riletta e verificata)**: il disco riunito in un unico file
  `.iso`, quello che si masterizza. Lasciala selezionata. Una volta fatta l'immagine, BDStyler la rilegge
  per verificarla. È anche ciò che permette di verificare più tardi un disco masterizzato ([Verificare un
  disco](10-burning.md#verificare-un-disco)).
* **Immagine ISO**: dove va l'immagine, proposta accanto al progetto.
* **Masterizza il disco alla fine della compilazione**: selezionala per masterizzare senza aspettare, se
  c'è già un disco vergine nel masterizzatore (vedi [Masterizzare](10-burning.md)).

## Codifica

Queste impostazioni vengono salvate con il progetto.

* **Disco**: **BD-25 (25 GB, uno strato)** o **BD-50 (50 GB, due strati)**: il disco vergine che
  masterizzerai. BDStyler verifica che il disco possa contenere tutto.
* **Video**: come vengono convertiti i video.
  * **Qualità standard (CRF 19)**: una qualità costante, molto buona, con le impostazioni Blu-ray di
    x264. La dimensione dipende dai video. Quasi sempre la scelta giusta.
  * **Alta qualità (CRF 17)**: un'immagine ancora più fedele, e file più grandi.
  * **Adattato al disco**: BDStyler calcola la qualità che riempie il disco scelto, senza superarlo.
    Utile quando i video sono lunghi: tre ore di video su un BD-25, per esempio. Le verifiche ti avvisano
    se la qualità diventasse troppo bassa per l'alta definizione.
* **Sottotitoli**: la dimensione (**Piccoli**, **Normali**, **Grandi**) e il colore (**Bianchi**,
  **Gialli**) di tutti i sottotitoli disegnati a partire da testo. I sottotitoli copiati da un video
  Blu-ray mantengono il loro aspetto.
* **Modalità bozza: codifica rapida, NON conforme (per prove)**: converte molto più in fretta, ma senza
  seguire le regole del Blu-ray. Utile per verificare rapidamente un progetto su un computer; **non
  masterizzare mai una bozza**: BDStyler non la propone per la masterizzazione.

Non serve aprire questa finestra per vedere che effetto hanno le impostazioni **Disco** e **Video** sulla
dimensione, né per cambiarle: l'**indicatore delle dimensioni** della finestra principale mostra, mentre
modifichi, il massimo spazio che il disco può occupare, e il suo menu sceglie il disco e la qualità dei
video, nelle stesse impostazioni del progetto. Conta ogni video alla sua velocità massima, quindi è un
limite superiore, mai una promessa, e diventa ambra oltre il 90 % del disco ([L'indicatore delle
dimensioni](04-the-window.md#lindicatore-delle-dimensioni)). È disattivato mentre questa finestra è aperta.

## Le verifiche

Prima che tu faccia clic su **Compila**, l'elenco **Verifiche** dice ciò che BDStyler ha trovato, riga
per riga:

* **✗**, in rosso: un **errore**. Il disco non si può creare finché non lo correggi. La riga dice che cosa
  e dove.
* **⚠**: un **avviso**. Il disco si può creare, ma qualcosa non sarà come forse ti aspetti: un video i cui
  fotogrammi al secondo vengono convertiti, una traccia audio che perde qualità, un pulsante nascosto, un
  menu con musica (sperimentale), una dimensione superiore al 90 % del disco scelto (non è ancora stato
  masterizzato nessun disco riempito quasi al limite della capacità)…
* **✓**: una buona notizia, come il fatto che la dimensione stia nel disco scelto con spazio da vendere.

L'elenco dice anche come verranno convertiti i video e quanto spazio può occupare il disco, confrontato
con lo spazio libero sul tuo disco fisso.

Gli errori che più probabilmente incontrerai, e che cosa fare:

| Errore | Che cosa fare |
|---|---|
| Un titolo non ha video | riempi lo slot, oppure **Titoli › Rimuovi gli slot vuoti** |
| Un menu non ha nessun pulsante | aggiungi un pulsante: un menu di un disco ne ha bisogno di almeno uno |
| Un elemento esce dalla cornice del menu | rimettilo dentro la cornice di 1920 × 1080 |
| Un menu è 1280 × 720 | imposta la sua **Risoluzione** su 1920 × 1080 |
| Manca un file (video, sottotitoli, musica) | rimettilo al suo posto, oppure sceglilo di nuovo |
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
  modesto o in alta qualità.
* Puoi continuare a fare altro. BDStyler si rifiuta di chiudersi mentre compila.
* **Annulla la compilazione** si ferma subito e cancella ciò che è stato scritto. Chiudere la finestra
  chiede prima una conferma.

Alla fine, la finestra indica **Completato.** e confronta la dimensione reale del disco con il disco
scelto: se un disco è troppo grande per un BD-25, viene indicato, con il consiglio di masterizzarlo su un
BD-50.

* **Apri la cartella** mostra la cartella del disco.
* **Diagnostica il disco** lo verifica (vedi sotto).
* **Masterizza il disco…** masterizza l'immagine ISO (vedi [Masterizzare](10-burning.md)), su tutti i dischi
  che chiedi ([Masterizzare più copie](10-burning.md#masterizzare-più-copie)). Senza un'immagine ISO,
  masterizza invece la cartella del disco, tramite un'immagine temporanea che BDStyler scrive prima e
  cancella dopo ([Masterizzare una cartella](10-burning.md#masterizzare-una-cartella)).

Se qualcosa non va, la finestra indica **Non riuscito.** e il motivo, nel registro; non viene tenuto
niente di scritto a metà. Se è fallita solo l'immagine ISO, la cartella del disco viene conservata.

## Verificare il disco

La **diagnostica** rilegge un disco finito con verifiche proprie, che non dipendono dal codice che l'ha
scritto, e poi lo apre con **libbluray**, la libreria usata da molti lettori e da VLC (se il tuo ffprobe
la include). Falla prima di masterizzare: un minuto ora può salvare un disco.

* Dopo una compilazione: **Diagnostica il disco**, che confronta il disco con il progetto.
* Per qualsiasi cartella di un disco o immagine ISO: **Disco › Diagnostica** (o **File › Diagnostica un
  disco**). Scegli il disco con **Cartella…** o **Immagine ISO…**; seleziona **Confronta con il progetto
  aperto** per verificarlo rispetto al progetto che hai aperto. Poi fai clic su **Diagnostica**.

![La diagnostica di un disco: ciò che contiene, le verifiche dei giudici indipendenti e ciò che libbluray ne fa](../../images/diagnosis.png)

Il rapporto dice ciò che il disco contiene (titoli, menu, tracce), ogni verifica fatta e il suo
risultato, ciò che libbluray ha trovato, e ciò che nessuna di queste verifiche può dimostrare: solo un
lettore può mostrare come si comporta un lettore. Leggere un disco pieno richiede qualche minuto; puoi
fermarlo.

Puoi anche diagnosticare un disco dopo averlo masterizzato: scegli l'unità del masterizzatore (come
`D:\`) con **Cartella…**.

## Provare il disco senza masterizzarlo

* **VLC** apre una cartella di un disco o un'immagine ISO: un modo rapido per vedere i video, sentire
  l'audio e vedere i sottotitoli. Non è una prova dei menu: VLC non gestisce tutti i tipi di menu Blu-ray.
* Su Windows, un doppio clic su un'immagine ISO la apre come un disco in un'unità, per vederne i file.

Avanti: [Masterizzare](10-burning.md).
