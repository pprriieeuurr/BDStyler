# 10. Masterizzare

Masterizzare scrive l'immagine ISO su un disco vergine. BDStyler la masterizza da sé, verifica il disco
rileggendolo per intero e lo espelle.

> [!IMPORTANT]
> La masterizzazione di BDStyler è stata provata su **Windows**, con **un solo** masterizzatore (un LG
> BU40N esterno USB) e dischi da 25 GB. Su macOS e Linux non è mai stata provata con un vero
> masterizzatore: lì potresti preferire [lo strumento di masterizzazione del tuo
> sistema](#con-un-altro-programma). Masterizzare più copie, masterizzare una cartella e verificare un
> disco in seguito sono stati provati **solo sul masterizzatore simulato dei test**, mai su un vero
> masterizzatore né su un lettore. Vale anche per la masterizzazione dei **DVD** (sperimentale, dalla
> 2.6.0): **nessun DVD è stato masterizzato su un vero masterizzatore**.

## Quale disco comprare

| Disco | Si scrive | Serve per |
|---|---|---|
| **BD-R** 25 GB | una volta, per sempre | il disco finale: il più economico, lo leggono tutti i lettori Blu-ray |
| **BD-RE** 25 GB | più e più volte (prima viene cancellato) | le prove: masterizzare, guardare, correggere, rimasterizzare sullo stesso disco |
| BD-R o BD-RE da 50 GB («DL», due strati) | | video lunghi; BDStyler non ne ha ancora masterizzato nessuno |
| **DVD+R**, **DVD-R** 4,7 GB | una volta, per sempre | un [disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale) (AVCHD, sperimentale) |
| **DVD+RW**, **DVD-RW** 4,7 GB | più e più volte | le prove di un disco su DVD |
| **DVD+R DL** 8,5 GB (due strati) | una volta, per sempre | un DVD-9 (i DVD-R DL non vengono masterizzati) |

* **Inizia con un BD-RE** mentre impari: un errore non costa niente. Per un disco su DVD, inizia con un
  **DVD+RW** o un **DVD-RW**.
* Preferisci i BD-R normali ai «LTH» (venduti a meno, «Low To High»): alcuni lettori non li leggono.
* I dischi con cui BDStyler è stato provato portano il codice di supporto `CMCMAG-BA5` (BD-R da 25 GB) e
  il suo equivalente BD-RE, fabbricati da CMC Magnetics e venduti con vari marchi.

## Il masterizzatore

Qualsiasi masterizzatore Blu-ray (un'«unità BD-RE», interna o USB) dovrebbe andare bene; un
masterizzatore DVD non può masterizzare Blu-ray. Per un
[disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale) va bene qualsiasi unità che
masterizzi DVD, un masterizzatore DVD o un masterizzatore Blu-ray.

* Collega un masterizzatore USB direttamente al computer, non tramite un hub, e con il suo alimentatore se
  ne ha uno.
* Su un portatile, collega il caricabatterie e assicurati che il computer non vada in sospensione durante
  la masterizzazione.

## La finestra Masterizza il disco

Aprila con **Masterizza il disco…** alla fine di una compilazione, oppure con **Masterizza** nella barra
degli strumenti (**Masterizza un'immagine ISO…**) o con **File › Masterizza un'immagine ISO** per
masterizzare un'immagine fatta in precedenza. Per masterizzare una cartella del disco invece di
un'immagine, vedi [Masterizzare una cartella](#masterizzare-una-cartella).

![La finestra Masterizza il disco durante la scrittura: il masterizzatore e il suo BD-R vergine, la velocità, la verifica e l'espulsione, l'avanzamento e il registro](../../images/it/burn-dialog.webp)

* **Immagine**: l'immagine ISO da masterizzare, e la sua dimensione.
* **Masterizzatore**: i masterizzatori del computer. **Aggiorna** li cerca di nuovo, per esempio dopo
  averne collegato uno.
* **Disco**: ciò che contiene il masterizzatore scelto, esaminato ogni due secondi: inserisci un disco e
  la finestra lo vede da sola. Dice se il disco si può masterizzare e, se no, perché.
* **Velocità**: **Automatica** è la velocità più alta fino a 2× su un Blu-ray e fino a 4× su un DVD, la più
  sicura. Le altre sono quelle che il masterizzatore annuncia per quel disco, contate in multipli della
  velocità 1× del suo tipo (quella di un DVD è 1,385 MB/s, meno di un terzo di quella di un Blu-ray).
* **Copie**: quanti dischi masterizzare a partire dall'immagine, da 1 a 99 (vedi [Masterizzare più
  copie](#masterizzare-più-copie)). Vale 1 ogni volta che apri la finestra.
* **Verifica il disco dopo la masterizzazione**: il disco viene riletto per intero e confrontato con
  l'immagine, byte per byte. Lasciala: è l'unica prova che il disco è a posto.
* **Espelli il disco alla fine**. Con più copie, i dischi tra una copia e l'altra vengono sempre espulsi;
  questa casella è la scelta per l'ultimo.

Sotto le opzioni, **Strumento del sistema…** affida l'immagine al programma di masterizzazione del tuo
sistema (vedi [Con un altro programma](#con-un-altro-programma)) e **Verifica un disco** rilegge un disco
masterizzato in precedenza (vedi [Verificare un disco](#verificare-un-disco)); in basso, **Masterizza** avvia
la masterizzazione.

Su uno schermo piccolo, la finestra si apre senza superare lo schermo e, se lo schermo non può contenere le
impostazioni insieme all'avanzamento, queste vengono nascoste mentre un disco viene masterizzato o
verificato, così l'avanzamento, il registro e i pulsanti restano in vista; tornano quando ha finito.

### Scelte memorizzate

La finestra ritrova il tuo **masterizzatore**, la tua **velocità** e l'**espulsione** dell'ultima
masterizzazione: non le scegli a ogni disco. Vengono salvate quando una masterizzazione parte, con le tue
altre [preferenze](../../advanced-guide/06-files-and-settings.md#preferences-settingsjson), su questo
computer (mai nel progetto).

* Se quel masterizzatore oggi non è collegato, la finestra sceglie il primo e non dimentica la memoria:
  viene sostituita solo quando masterizzi con un altro masterizzatore.
* Una velocità che il disco non offre appare come **Automatica**, e viene richiesta di nuovo appena un
  disco la offre.
* **Verifica il disco dopo la masterizzazione** *non* viene memorizzata: è selezionata ogni volta. Un BD-R
  o un DVD±R si scrive una sola volta e la rilettura è l'unica prova che è a posto: non deve restare
  deselezionata per sbaglio da un disco al successivo. Deselezionarla vale solo per la finestra aperta.
* La [riga di comando](../../advanced-guide/07-command-line.md#burn-burn-an-image) usa le scelte memorizzate
  solo con `--saved-settings`, così che uno script faccia ogni volta la stessa cosa finché non le chiede.

Fai clic su **Masterizza**. BDStyler prende il masterizzatore (gli altri programmi non possono usarlo nel
frattempo), scrive l'immagine, chiude un BD-R o un DVD±R, rilegge tutto il disco e lo espelle.

* Il primo megabyte può richiedere mezzo minuto: il masterizzatore regola il suo laser sul disco.
* A 2×, un BD-R da 25 GB pieno richiede circa 45 minuti di scrittura, poi la verifica lo rilegge. Un BD-RE
  si scrive a circa metà velocità.
* **Arresta la masterizzazione** la ferma. Un disco scrivibile una sola volta (BD-R, DVD±R) la cui
  scrittura era iniziata è perso; uno riscrivibile (BD-RE, DVD±RW) si può rimasterizzare. Su un DVD-R, un
  arresto dopo che il masterizzatore ha riservato lo spazio del disco, prima che venga scritto qualcosa, può
  renderlo inutilizzabile, e la finestra lo dice.
* BDStyler si rifiuta di chiudersi mentre masterizza un disco, o mentre ne verifica uno.

La finestra termina con **Completato.**, **Non riuscito.** (e il motivo, nel registro) o **Arrestato.**.
**Masterizza un altro disco** rimasterizza la stessa immagine su un disco nuovo.

Una masterizzazione richiede tempo, e magari nel frattempo sei in un'altra finestra: BDStyler richiama la
tua attenzione quando finisce una masterizzazione o una verifica, e quando ti aspetta, per un disco o per
il tuo consenso prima di cancellarne uno (su Windows, il suo pulsante lampeggia nella barra delle
applicazioni).

### Un BD-RE

* Un BD-RE nuovo viene prima **formattato**, rapidamente, e poi masterizzato.
* Un BD-RE che contiene qualcosa viene cancellato solo con il tuo consenso: BDStyler chiede **Cancellare
  il disco?**, indicando ciò che il disco contiene.

### Un DVD (sperimentale)

Dalla 2.6.0, BDStyler masterizza anche i DVD registrabili, per un
[disco su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale): un progetto il cui **Disco** è
**DVD-5 AVCHD** o **DVD-9 AVCHD**.

> [!WARNING]
> Nessun DVD è stato masterizzato con BDStyler su un vero masterizzatore: la parte DVD è stata provata solo
> sul masterizzatore simulato dei test. Fai la prima prova con un **DVD+RW** o un **DVD-RW**.

* **I dischi**: **DVD+R**, **DVD+R DL** e **DVD-R** si scrivono una volta e vengono chiusi; **DVD+RW** e
  **DVD-RW** si possono masterizzare di nuovo. Un DVD-9 richiede un **DVD+R DL**: BDStyler non masterizza i
  DVD-R DL, né i DVD-RAM, né i DVD+RW DL, né i CD (su macOS, dove non vede il disco,
  non può rifiutarli).
* **DVD riscrivibili**: un DVD+RW nuovo viene formattato mentre viene scritto. Un DVD+RW che contiene dati
  viene sovrascritto, e un DVD-RW che contiene dati viene prima cancellato (una cancellazione rapida), in
  entrambi i casi solo con il tuo consenso (**Cancellare il disco?**). Un DVD-RW vergine viene scritto come
  un DVD-R.
* Il disco viene riletto e confrontato con l'immagine, come un Blu-ray.
* **L'immagine di un disco Blu-ray masterizzata su un DVD non è un disco AVCHD**, e la maggior parte dei
  lettori non la leggerà. La finestra chiede prima conferma (**Un Blu-ray su un DVD?**, **Masterizzare
  comunque?**), e la riga di comando stampa lo stesso avviso e prosegue. Su macOS, dove BDStyler non può
  vedere il disco, non avvisa. Per mettere un disco su un DVD, compila un progetto il cui disco è un DVD-5 o
  un DVD-9.
* Su macOS è `hdiutil` a masterizzare, come per i Blu-ray; non è mai stato provato con un DVD, e lì
  **Automatica** gli chiede 2×, anche per un DVD.

### Perché 2×

I masterizzatori annunciano velocità di 4×, 6× o più. Con il masterizzatore e i dischi con cui BDStyler è
stato provato, la velocità massima (6×) chiudeva male i dischi, e tre BD-R a cui era stato chiesto 4× sono
stati rifiutati al loro primissimo settore e sono andati persi. Per questo, dalla versione 1.0, BDStyler
masterizza al massimo a 2×, a meno che tu non scelga un'altra velocità. Scegline una più alta solo se sai
che i tuoi dischi e il tuo masterizzatore la reggono. (Su un DVD, **Automatica** arriva fino a 4×, una
velocità che BDStyler non ha mai provato.)

## Masterizzare più copie

Porta **Copie** al numero di dischi che vuoi e fai clic su **Masterizza**. BDStyler masterizza il primo, lo
verifica (se la casella è selezionata) e lo **espelle**, poi dice **Inserisci il disco successivo: copia 2
su 3** e aspetta. Estrai il disco masterizzato, inserisci un disco vergine, chiudi il cassetto: la
masterizzazione parte **da sola**, con la stessa velocità e le stesse opzioni, e così via fino all'ultima
copia. Il titolo della finestra dice quale copia è in corso e il registro annota ciascuna copia. Alla fine
la finestra dice **3 copie masterizzate.**

Se il masterizzatore non ha potuto aprire il cassetto, la finestra dice invece **Estrai il disco
masterizzato, poi inserisci il successivo**: estrai il disco a mano.

Mentre aspetta, il pulsante **Masterizza la copia 2 su 3** è grigio e il pulsante **Arresta la serie**
rinuncia alle copie rimaste (quelle già masterizzate sono buone). Chiudere la finestra fa lo stesso, senza
alcuna domanda, perché non si sta scrivendo nulla.

### Come BDStyler capisce che hai cambiato il disco

Un masterizzatore non dice mai «questo è un altro disco». BDStyler lo osserva ogni due secondi e considera
un disco come la copia successiva solo quando ha la **prova** che il disco è stato cambiato dopo l'ultima
masterizzazione:

* il masterizzatore è stato visto **vuoto** (cassetto aperto, o nessun disco) in un qualche momento da
  allora; oppure
* il disco è di una **marca diversa** da quello appena masterizzato (il suo codice di supporto è
  diverso).

Così il disco appena masterizzato che rimetti subito dentro non viene mai masterizzato di nuovo per
sbaglio: un disco chiuso (BD-R, DVD±R) viene rifiutato perché già masterizzato, e uno riscrivibile, come un
BD-RE (che si potrebbe cancellare), viene lasciato stare, con il testo **Il disco nel masterizzatore non è
stato cambiato**. Apri il cassetto, estrai il disco, inserisci il successivo.

Ne derivano tre limiti:

* Se sostituisci il disco in meno di due secondi con un altro della **stessa marca**, BDStyler non ha visto
  il cassetto aperto e non lo sa: dice **Il disco nel masterizzatore non è stato cambiato** finché non ha
  visto il masterizzatore vuoto. Apri il cassetto, aspetta un momento, chiudilo sul disco nuovo.
* **Un disco riscrivibile (BD-RE, DVD±RW) che estrai e rimetti conta come un altro disco**: il suo cassetto
  è stato visto aperto e nulla sul disco dice che contiene la copia appena masterizzata. Viene allora scritto
  di nuovo con la stessa immagine, dopo la solita domanda **Cancellare il disco?**. Fai attenzione a non
  rimettere lo stesso disco.
* Per un disco riscrivibile che contiene dati viene fatta la domanda, come per ogni masterizzazione:
  rispondi **No** e BDStyler lascia stare il disco e continua ad aspettarne un altro; non chiede di nuovo per
  lo stesso disco, ma solo per uno che era fuori dal masterizzatore ed è tornato.

Le altre regole di una serie:

* Una copia che **fallisce** (la verifica trova una differenza, il masterizzatore smette di rispondere, il
  disco non si riesce a chiudere) interrompe la serie, e la finestra dice **Copie masterizzate: 1 su 3**.
  Il disco successivo non viene masterizzato da solo: scegli tu che cosa fare. Un disco che il
  masterizzatore non ha potuto chiudere non conta come copia.
* **Arresta la masterizzazione** durante una copia interrompe anche la serie.
* La cartella del disco viene scritta come immagine ISO **una sola volta**, per la prima copia, e conservata
  per le successive; viene cancellata quando la serie finisce, comunque finisca (vedi [Masterizzare una
  cartella](#masterizzare-una-cartella)).
* Il tuo masterizzatore, la velocità e l'espulsione vengono memorizzati a partire dalla **prima** copia,
  come per una masterizzazione singola: l'espulsione che una serie impone tra due copie non è ciò che
  viene salvato. Il numero di copie non viene memorizzato.
* **Verifica un disco** non è disponibile mentre la serie aspetta il disco successivo.
* **macOS**: il sistema non dice che cos'è il disco, quindi BDStyler non può vedere che è stato cambiato.
  **Copie** è grigia lì: masterizza i dischi uno alla volta, con **Masterizza un altro disco**.
* È stato provato solo sul masterizzatore simulato, non su uno vero.

Dalla riga di comando, [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#--copies-several-discs-in-a-row)
fa la stessa cosa e si ferma alla prima copia che fallisce. [Il motore di
masterizzazione](../../advanced-guide/09-burning-engine.md#between-two-copies) spiega perché il solo codice
di supporto non basta.

## Verificare un disco

**Verifica un disco** rilegge il disco che si trova nel masterizzatore dal suo primo settore e lo confronta
con l'immagine, byte per byte, come la verifica che chiude una masterizzazione. **Sul disco non viene
scritto nulla.** Usalo per riesaminare un disco, giorni dopo, in un altro masterizzatore, o quando hai
masterizzato senza selezionare **Verifica il disco dopo la masterizzazione**.

Il pulsante è disponibile quando la finestra contiene un'**immagine ISO** e il masterizzatore contiene un
disco che ha qualcosa sopra: un BD-R o un DVD±R già masterizzato, o un disco riscrivibile (BD-RE, DVD±RW)
non vuoto. Altrimenti è grigio, e il suo suggerimento dice perché:

| Che cosa contiene il masterizzatore | Perché il pulsante è grigio |
|---|---|
| un disco vergine | non c'è nulla da verificare |
| nessun disco, o un disco non ancora pronto | inserisci il disco, o aspetta: il masterizzatore lo sta esaminando |
| un disco di un altro tipo (un CD, un DVD-RAM, un DVD-R DL…) | BDStyler masterizza e verifica solo BD-R, BD-RE, DVD±R (anche i DVD+R DL) e DVD±RW |
| una cartella del disco invece di un'immagine | l'immagine masterizzata viene cancellata alla fine della masterizzazione, e un'immagine scritta di nuovo più tardi non è identica alla prima (ognuna porta l'ora in cui è stata creata, al secondo): confronta un disco con l'immagine ISO, oppure seleziona **Verifica il disco dopo la masterizzazione** |
| macOS | macOS non rilegge un disco senza masterizzarlo |
| una serie che aspetta il disco successivo | il pulsante è nascosto: il disco successivo è quello da masterizzare |

Durante la verifica l'avanzamento mostra ciò che viene letto, **Arresta la verifica** la ferma **subito**,
senza domande perché non c'è nulla in gioco, e chiudere la finestra fa lo stesso. BDStyler si rifiuta di
chiudersi mentre un disco viene verificato, e nel frattempo non avviene nessun altro esame del
masterizzatore. Alla fine:

* **Disco verificato: è identico all'immagine.** Il disco viene espulso se **Espelli il disco alla fine**
  è selezionata; non è quindi più nel masterizzatore.
* Una **differenza** viene indicata con il suo settore (**Il disco masterizzato differisce dall'immagine al
  settore 10**): il disco non viene espulso, resta lì perché tu lo possa esaminare. Un disco che non si
  riesce a leggere dice dove.
* Un **disco riscrivibile** (BD-RE, DVD±RW) viene confrontato solo sulla lunghezza dell'immagine, qualunque
  cosa contenga d'altro, e il verdetto lo dice: **Disco verificato: l'immagine (1,80 GB) si ritrova identica
  sul disco, che contiene 23,65 GB; il resto non è stato confrontato.** Le stesse parole valgono per
  qualsiasi disco che contiene più della sua immagine (a parte il riempimento dell'ultimo blocco): è stata
  provata solo l'immagine, non ciò che la segue.

Una verifica non cambia nessuna delle tue scelte memorizzate. È la stessa verifica di [`bdstyler-cli burn
--verify-only`](../../advanced-guide/07-command-line.md#--verify-only-check-a-disc-without-burning) e, come
questa, è stata provata solo sul masterizzatore simulato.

## Masterizzare una cartella

Una cartella del disco, quella che contiene `BDMV` (la cartella di una compilazione, o qualsiasi cartella
del disco fatta in un altro modo), si può masterizzare senza la sua immagine ISO: **Masterizza** nella
barra degli strumenti (**Masterizza una cartella del disco…**) o **File › Masterizza una cartella del
disco** chiede la cartella, e **Masterizza il disco…** alla fine di una compilazione che non ha creato
un'immagine ISO masterizza la cartella del disco appena scritta. Una cartella che non contiene `BDMV` viene
rifiutata, e la finestra lo dice.

La finestra è la stessa, con **Cartella:** al posto di **Immagine:** e la dimensione della cartella. Dietro
le quinte, BDStyler fa una cosa in più:

1. Scrive l'**immagine ISO** della cartella, in una cartella temporanea (`bdstyler-image-…`) accanto alla
   cartella se quel disco fisso ha lo spazio, altrimenti nella cartella temporanea del sistema. Il
   masterizzatore non viene ancora toccato, e **Arresta la masterizzazione** ferma anche questa parte.
2. Masterizza quell'immagine e rilegge il disco, come per qualsiasi immagine.
3. **Cancella l'immagine**, comunque finisca: completata, non riuscita o arrestata. Se un file non si
   riesce a cancellare (su Windows un antivirus può tenerlo per un momento), la finestra lo nomina perché
   tu lo cancelli.

Da sapere:

* **Spazio su disco e tempo.** L'immagine è grande quanto ciò che contiene il disco, fino a 25 GB (o 50;
  4,7 o 8,5 GB per un DVD): il disco fisso ha bisogno di quello spazio per tutta la masterizzazione e, per un
  disco pieno, scrivere l'immagine richiede minuti prima che il masterizzatore parta. La finestra dice quanto
  spazio manca, se non ce n'è abbastanza.
* **Che cosa prova la verifica.** La rilettura confronta il disco con *quell'immagine*: prova la
  masterizzazione, come per un'immagine. Le immagini che BDStyler scrive dalla stessa cartella in momenti
  diversi non sono identiche (ognuna porta l'ora in cui è stata creata, al secondo), quindi la cartella non
  si può confrontare di nuovo con un disco in seguito, e **un disco masterizzato da una cartella non si può
  verificare più tardi**: **Verifica un disco** è grigio per una cartella, e `bdstyler-cli burn
  --verify-only` prende un'immagine. Per conservare il modo di verificare un disco in seguito, compila
  con la sua immagine ISO e conserva l'immagine.
* **Un disco riscrivibile che contiene qualcosa.** BDStyler lo chiede prima di cancellarlo, *prima* di
  scrivere l'immagine. Quando l'immagine è pronta, esamina di nuovo il disco: se nel frattempo è stato
  inserito un altro disco, non scrive nulla e lo dice; ricomincia.
* **Masterizza un altro disco** scrive di nuovo l'immagine per il disco successivo: due dischi
  masterizzati così portano gli stessi file, ma non sono necessariamente identici byte per byte
  (l'immagine porta l'ora in cui è stata creata). Per più copie di una stessa immagine, imposta
  **Copie**, oppure usa
  [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#a-disc-folder-instead-of-an-image):
  l'immagine viene scritta una sola volta, per la prima copia, e cancellata quando la serie finisce.
* **Strumento del sistema…** è disattivato per una cartella, perché gli strumenti del sistema prendono
  un'immagine. Compila con l'immagine ISO, oppure esegui `bdstyler-cli burn --system-tool FOLDER`, che
  scrive l'immagine accanto alla cartella e la conserva per lo strumento: la cancelli tu in seguito.
* BDStyler si rifiuta di chiudersi mentre l'immagine viene scritta, come mentre il disco viene
  masterizzato o verificato.
* È stato provato solo sul masterizzatore simulato: **nessun disco è ancora stato masterizzato da una
  cartella su un vero masterizzatore**, e nessuno è stato provato su un lettore.

## Con un altro programma

* **Strumento del sistema…**, nella finestra, apre lo strumento di masterizzazione del tuo sistema con
  l'immagine: **Masterizzatore immagini disco di Windows** su Windows, **Brasero**, **K3b** o **Xfburn**
  su Linux e, su macOS, una finestra del Terminale che masterizza appena c'è un disco nell'unità
  (BDStyler chiede prima). Poi segui la masterizzazione in quello strumento.
* Va bene anche qualsiasi programma di masterizzazione che scriva immagini ISO su dischi Blu-ray (o su DVD,
  per un disco su DVD): l'immagine ISO è un'immagine standard.

## Dopo la masterizzazione

* **Scrivi sul disco** con un pennarello fatto per i dischi. Non attaccarci un'etichetta di carta: può
  sbilanciare il disco nel lettore.
* **Provalo sul tuo lettore** prima di masterizzare delle copie: i menu, ogni pulsante, i capitoli, le
  lingue, i sottotitoli, il tasto **Top Menu**.
* **Racconta al progetto BDStyler com'è andata**, bene o male, con la marca e il modello del lettore: vedi
  [Ottenere aiuto](11-troubleshooting.md#ottenere-aiuto). Ogni rapporto su un nuovo lettore aiuta.

Avanti: [Quando qualcosa non va](11-troubleshooting.md).
