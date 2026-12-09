# 10. Masterizzare

Masterizzare scrive l'immagine ISO su un disco vergine. BDStyler la masterizza da sé, verifica il disco
rileggendolo per intero e lo espelle.

> [!IMPORTANT]
> La masterizzazione di BDStyler è stata provata su **Windows**, con **un solo** masterizzatore (un LG
> BU40N esterno USB) e dischi da 25 GB. Su macOS e Linux non è mai stata provata con un vero
> masterizzatore: lì potresti preferire [lo strumento di masterizzazione del tuo
> sistema](#con-un-altro-programma).

## Quale disco comprare

| Disco | Si scrive | Serve per |
|---|---|---|
| **BD-R** 25 GB | una volta, per sempre | il disco finale: il più economico, lo leggono tutti i lettori Blu-ray |
| **BD-RE** 25 GB | più e più volte (prima viene cancellato) | le prove: masterizzare, guardare, correggere, rimasterizzare sullo stesso disco |
| BD-R o BD-RE da 50 GB («DL», due strati) | | video lunghi; BDStyler non ne ha ancora masterizzato nessuno |

* **Inizia con un BD-RE** mentre impari: un errore non costa niente.
* Preferisci i BD-R normali ai «LTH» (venduti a meno, «Low To High»): alcuni lettori non li leggono.
* I dischi con cui BDStyler è stato provato portano il codice di supporto `CMCMAG-BA5` (BD-R da 25 GB) e
  il suo equivalente BD-RE, fabbricati da CMC Magnetics e venduti con vari marchi.

## Il masterizzatore

Qualsiasi masterizzatore Blu-ray (un'«unità BD-RE», interna o USB) dovrebbe andare bene; un
masterizzatore DVD non può masterizzare Blu-ray.

* Collega un masterizzatore USB direttamente al computer, non tramite un hub, e con il suo alimentatore se
  ne ha uno.
* Su un portatile, collega il caricabatterie e assicurati che il computer non vada in sospensione durante
  la masterizzazione.

## La finestra Masterizza il disco

Aprila con **Masterizza il disco…** alla fine di una compilazione, con **Disco › Masterizza**, oppure con
**File › Masterizza un'immagine ISO** per masterizzare un'immagine fatta in precedenza.

![La finestra Masterizza il disco durante la scrittura: il masterizzatore e il suo BD-R vergine, la velocità, la verifica e l'espulsione, l'avanzamento e il registro](../../images/burn-dialog.png)

* **Immagine**: l'immagine ISO da masterizzare, e la sua dimensione.
* **Masterizzatore**: i masterizzatori del computer. **Aggiorna** li cerca di nuovo, per esempio dopo
  averne collegato uno.
* **Disco**: ciò che contiene il masterizzatore scelto, esaminato ogni due secondi: inserisci un disco e
  la finestra lo vede da sola. Dice se il disco si può masterizzare e, se no, perché.
* **Velocità**: **Automatica** è la velocità più alta fino a 2×, la più sicura. Le altre sono quelle che il
  masterizzatore annuncia per quel disco.
* **Verifica il disco dopo la masterizzazione**: il disco viene riletto per intero e confrontato con
  l'immagine, byte per byte. Lasciala: è l'unica prova che il disco è a posto.
* **Espelli il disco alla fine**.

Fai clic su **Masterizza**. BDStyler prende il masterizzatore (gli altri programmi non possono usarlo nel
frattempo), scrive l'immagine, chiude un BD-R, rilegge tutto il disco e lo espelle.

* Il primo megabyte può richiedere mezzo minuto: il masterizzatore regola il suo laser sul disco.
* A 2×, un BD-R da 25 GB pieno richiede circa 45 minuti di scrittura, poi la verifica lo rilegge. Un BD-RE
  si scrive a circa metà velocità.
* **Arresta la masterizzazione** la ferma. Un BD-R la cui scrittura era iniziata è perso; un BD-RE si può
  rimasterizzare.
* BDStyler si rifiuta di chiudersi mentre masterizza un disco.

La finestra termina con **Completato.**, **Non riuscito.** (e il motivo, nel registro) o **Arrestato.**.
**Masterizza un altro disco** rimasterizza la stessa immagine su un disco nuovo.

### Un BD-RE

* Un BD-RE nuovo viene prima **formattato**, rapidamente, e poi masterizzato.
* Un BD-RE che contiene qualcosa viene cancellato solo con il tuo consenso: BDStyler chiede **Cancellare
  il disco?**, indicando ciò che il disco contiene.

### Perché 2×

I masterizzatori annunciano velocità di 4×, 6× o più. Con il masterizzatore e i dischi con cui BDStyler è
stato provato, la velocità massima (6×) chiudeva male i dischi, e tre BD-R a cui era stato chiesto 4× sono
stati rifiutati al loro primissimo settore e sono andati persi. Per questo, dalla versione 1.0, BDStyler
masterizza al massimo a 2×, a meno che tu non scelga un'altra velocità. Scegline una più alta solo se sai
che i tuoi dischi e il tuo masterizzatore la reggono.

## Con un altro programma

* **Strumento del sistema…**, nella finestra, apre lo strumento di masterizzazione del tuo sistema con
  l'immagine: **Masterizzatore immagini disco di Windows** su Windows, **Brasero**, **K3b** o **Xfburn**
  su Linux e, su macOS, una finestra del Terminale che masterizza appena c'è un disco nell'unità
  (BDStyler chiede prima). Poi segui la masterizzazione in quello strumento.
* Va bene anche qualsiasi programma di masterizzazione che scriva immagini ISO su dischi Blu-ray:
  l'immagine ISO è un'immagine standard.

## Dopo la masterizzazione

* **Scrivi sul disco** con un pennarello fatto per i dischi. Non attaccarci un'etichetta di carta: può
  sbilanciare il disco nel lettore.
* **Provalo sul tuo lettore** prima di masterizzare delle copie: i menu, ogni pulsante, i capitoli, le
  lingue, i sottotitoli, il tasto **Top Menu**.
* **Racconta al progetto BDStyler com'è andata**, bene o male, con la marca e il modello del lettore: vedi
  [Ottenere aiuto](11-troubleshooting.md#ottenere-aiuto). Ogni rapporto su un nuovo lettore aiuta.

Avanti: [Quando qualcosa non va](11-troubleshooting.md).
