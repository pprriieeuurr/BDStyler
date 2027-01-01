# 7. I pulsanti

Un pulsante è ciò che rende interattivo un menu: lo spettatore lo evidenzia con le frecce del telecomando
e lo conferma con **OK**. Ogni pulsante ha un **aspetto** (in tre stati), una o più **azioni** e dei
**vicini** (il pulsante a cui porta ogni freccia).

Aggiungine uno con **Pulsante**, nella barra degli strumenti (o **B**). Le sue proprietà riempiono il
riquadro di destra: l'etichetta e le azioni nella scheda **Proprietà**, l'aspetto nella scheda **Stile**,
le frecce nella scheda **Navigazione**.

## L'etichetta e il carattere

* **Etichetta** (scheda **Proprietà**): il testo scritto sul pulsante, come «Riproduci» o «Capitolo 3».
* **Carattere**, **Dimensione**, **Grassetto**, **Corsivo** (scheda **Stile**): come per un testo.

### Il contorno e l'ombra dell'etichetta

Le sezioni **Contorno del testo** e **Ombra del testo** della scheda **Stile**, sotto il carattere, mantengono
leggibile un'etichetta su una foto o su un video dietro il menu. Si regolano come quelle di un testo
([I testi](06-menus.md#i-testi), [Le ombre](06-menus.md#le-ombre)) e valgono per i tre stati. Le lettere
conservano la dimensione, il posto e le righe.

* Fanno parte delle tre immagini del pulsante: ciò che uscirebbe dal pulsante (il suo riquadro, con la targhetta
  di un [testo separato dall'immagine](#il-testo-separato-dallimmagine)) viene tagliato. Lascia spazio al
  pulsante intorno alle lettere per un contorno largo o un'ombra lontana.
* I loro colori sono tra i 254 che i pulsanti di un menu si dividono: un'ombra morbida aggiunge sfumature.
* I pulsanti nuovi, i modelli e i menu a comparsa già pronti non ne hanno finché non li attivi; un menu dei
  capitoli generato riprende quelli del pulsante di cui prende l'aspetto. Un menu a comparsa che BDStyler rifà
  da sé conserva i tuoi; **Rifai il menu a comparsa** riparte senza.
* L'applicazione **Android** li regola anche. **Non provato su un lettore da salotto.**

## L'aspetto, in tre stati

Un pulsante viene disegnato tre volte, perché lo spettatore deve vedere dov'è l'evidenziazione:

* **Normale**: il pulsante quando non è evidenziato;
* **Selezionato**: il pulsante evidenziato dalle frecce;
* **Attivato**: il pulsante nel momento in cui si preme **OK**, prima che avvenga la sua azione.

La sezione **Aspetto (3 stati)** della scheda **Stile** ha una scheda per ogni stato, con:

* **Sfondo**: il colore dell'interno del pulsante (completamente trasparente per un pulsante fatto solo
  di testo);
* **Bordo** e **Spessore**: la cornice che lo circonda;
* **Testo**: il colore dell'etichetta.

**Raggio degli angoli** arrotonda gli angoli di un rettangolo o di un fumetto, per i tre stati (vedi
[La forma di un pulsante](#la-forma-di-un-pulsante)). Per vedere tutti i pulsanti del menu in uno stato, usa
**Visualizza**, in basso nella finestra: **Stato normale**, **Stato selezionato** o **Stato attivato**.

Per dare in una volta lo stesso carattere e lo stesso aspetto a più pulsanti, selezionali tutti
([lo stile di più elementi](06-menus.md#lo-stile-di-più-elementi-insieme)).

> [!TIP]
> Fai in modo che lo stato **Selezionato** si distingua chiaramente: un altro colore di sfondo, o un bordo
> spesso. Su un televisore visto dal divano, un cambiamento sottile passa inosservato.

## La forma di un pulsante

**Forma** (dalla 2.3.0), in alto nella sezione **Aspetto (3 stati)** della scheda **Stile**, dà a un pulsante
una delle quindici [forme delle decorazioni](06-menus.md#le-forme): rettangolo (predefinito, come prima),
ellisse, triangolo, rombo, stella, cuore, freccia, fumetto e le altre. Un pulsante ha **una sola forma per i
suoi tre stati**: da uno stato all'altro cambiano i colori, il bordo e l'immagine. Ogni scelta è un passo per
**Ctrl+Z**.

* Lo **sfondo**, il **bordo** e un'[immagine](#le-immagini-su-un-pulsante) seguono il contorno, e l'immagine
  è tagliata su di esso. Una [miniatura video](#le-miniature-video) sta all'interno della forma, dove può
  essere molto più piccola che in un rettangolo, soprattutto in una forma stretta come un triangolo o una
  croce: ingrandisci il pulsante per vederla.
* L'**etichetta** conserva la larghezza che ha in un rettangolo e si mette dove la forma lascia più spazio.
  In una forma che si restringe, come un triangolo, un rombo o una stella, un'etichetta lunga sporge dal
  contorno, sul menu: ingrandisci il pulsante o rimpicciolisci le lettere.
* **Raggio degli angoli** arrotonda solo gli angoli di un **rettangolo** e di un **fumetto**; è disattivato
  per le altre forme.
* Per il disco, un pulsante resta tutto il suo **riquadro**, il rettangolo che lo contiene: tieni separati i
  riquadri di due pulsanti, anche quando le loro forme non si toccano. Quando il suo
  [testo è separato dall'immagine](#il-testo-separato-dallimmagine), quel riquadro contiene sia l'immagine
  sia il testo.
* L'applicazione **Android** mostra una forma scelta al computer e la conserva, ma non permette di
  sceglierne una.

Le forme sui pulsanti **non sono ancora state provate su un lettore**.

## Le immagini su un pulsante

Al posto di un colore uniforme, un pulsante può mostrare un'immagine: un'illustrazione, una fotografia,
un'icona. Si sceglie nella sezione **Aspetto (3 stati)** della scheda **Stile**, con gli stessi tipi di file
di un'immagine fissa del menu (PNG, JPEG, BMP, GIF, WebP o TIFF). Un pulsante senza immagine mostra il suo
colore uniforme, come prima.

* **Immagine dei tre stati** (sopra le schede degli stati): un'immagine per il pulsante, nei suoi tre stati.
  **…** sceglie il file, **×** lo toglie, e il campo accetta anche un percorso digitato o incollato. Sotto,
  **Adattamento** dice come l'immagine riempie il pulsante: **Riempi (ritaglia)** (il valore predefinito) lo
  copre e taglia ciò che sborda, **Adatta** mostra l'immagine intera e lascia lo sfondo intorno, e **Allunga**
  le dà la forma del pulsante.
* **Immagine**, in fondo a ogni scheda degli stati (**Normale**, **Selezionato**, **Attivato**): un'immagine
  per quel solo stato, che quello stato mostra **al posto** di quella dei tre stati. Se resta vuota, lo stato
  mostra l'immagine dei tre stati, o nessuna se non ce n'è.

Ogni scelta, modifica o rimozione vale un solo passo per **Ctrl+Z**. L'immagine compare subito nell'editor,
nello stato scelto con **Visualizza** in basso nella finestra.

Come viene disegnato, da dietro a davanti: il colore di **Sfondo** dello stato, l'immagine, il **Bordo**, poi
l'**etichetta**. Quindi:

* l'immagine riempie tutto il pulsante, bordo compreso, ed è tagliata sul contorno del pulsante (i suoi
  angoli arrotondati, per un rettangolo);
* lo **Sfondo** è la piastra dietro l'immagine: si vede dove l'immagine è trasparente, e attraverso di essa
  dove è traslucida. Per un'immagine che deve stare da sola, rendi lo sfondo completamente trasparente;
* l'**etichetta** resta sopra l'immagine. Lasciala vuota per un'illustrazione che porta il proprio testo,
  oppure scegli un colore di **Testo** che si legga sull'immagine;
* con un'immagine sola per i tre stati, ciò che distingue gli stati è ciò che viene disegnato sopra: uno
  **Sfondo** traslucido, un **Bordo** spesso di un colore ben visibile per **Selezionato**, il colore del
  testo. Oppure dai allo stato **Selezionato** un'immagine tutta sua.

> [!WARNING]
> Un'immagine che non c'è più quando si crea il disco (spostata, eliminata) o che non si può leggere lascia
> il semplice riquadro in quello stato: lo sfondo, il bordo e l'etichetta, senza nessuna immagine. La finestra
> **Compila il disco** lo segnala, indicando il menu, il pulsante e il file, prima che venga codificato
> qualsiasi cosa, e il disco viene comunque creato. Nell'editor il semplice riquadro compare subito.

> [!NOTE]
> I pulsanti di un menu si dividono **254 colori** in tutto. Un'immagine fatta di pochi colori uniformi li
> mantiene; una fotografia viene ridotta ai colori rimasti, quindi può mostrare delle **bande** dove sfuma,
> e molti pulsanti con molte fotografie rendono la riduzione più grossolana per tutti. Un'immagine viene
> inoltre ridotta alla dimensione del pulsante, quindi una fotografia molto grande non pesa sul disco più di
> una piccola. Le immagini sui pulsanti **non sono ancora state provate su un lettore**: crea prima un disco
> riscrivibile o una cartella ([Creare il disco](09-making-the-disc.md)), e provalo sul tuo lettore.

[Come viene disegnata l'immagine e scritta sul disco](../../advanced-guide/04-menus-in-depth.md#the-picture-of-a-button).

## Che cosa fa un pulsante: le sue azioni

La sezione **Azioni alla conferma** della scheda **Proprietà** elenca ciò che succede quando lo spettatore
preme **OK**. Il pulsante **+** (**Aggiungi un'azione**) ne aggiunge una; per ogni azione, scegli il tipo:

| Azione | Fa | Impostazioni |
|---|---|---|
| **Nessuna azione** | niente | |
| **Riproduci un titolo** | riproduce un titolo dall'inizio | **Titolo** |
| **Riproduci titoli di seguito** | riproduce più titoli, uno dopo l'altro ([più sotto](#riprodurre-titoli-di-seguito)) | **Titoli riprodotti di seguito** |
| **Vai a un menu** | mostra un menu | **Menu**; **(menu principale)** segue il menu principale anche se lo cambi in seguito |
| **Riproduci da un capitolo** | riproduce un titolo da uno dei suoi capitoli | **Titolo**, **Capitolo** |
| **Riprendi la riproduzione** (sperimentale) | torna al video che è stato lasciato, dov'era ([più sotto](#il-pulsante-riprendi-sperimentale)) | nessuna |
| **Scegli la traccia audio** | cambia la traccia audio | **Scegli per**: il suo numero sul disco, o la sua [lingua](#scegliere-per-lingua) |
| **Scegli i sottotitoli** | mostra una traccia di sottotitoli, o nessuna | **Scegli per**: il suo numero (o **Disattivati**), o la sua [lingua](#scegliere-per-lingua) |

Un pulsante può combinare più azioni: **Scegli la traccia audio** 2, poi **Scegli i sottotitoli** 1, poi
**Riproduci un titolo**: lo spettatore ottiene il film nella seconda lingua con i primi sottotitoli.
L'ordine dell'elenco non conta per le impostazioni, ma:

* un pulsante fa **un solo salto**: viene tenuto solo il primo **Riproduci**, **Vai a** o **Riprendi la
  riproduzione**, e le verifiche lo segnalano se ce ne sono altri;
* i numeri delle tracce sono quelli della colonna **Disco** della [scheda
  Titolo](05-videos-and-titles.md#tracce-audio).

**Sposta su**, **Sposta giù** ed **Elimina l'azione** riordinano e tolgono le azioni. BDStyler riassume le
azioni di un pulsante in una frase, come «Scegli la traccia audio 2 poi Riproduci il titolo «Film»».

### Riprodurre titoli di seguito

Novità della 2.11.0. Un solo pulsante può riprodurre più titoli uno dopo l'altro, senza tornare al menu tra
l'uno e l'altro: gli episodi di una serata, o i momenti di un matrimonio.

1. Seleziona il pulsante. In **Azioni alla conferma**, fai clic su **+**, e scegli **Riproduci titoli di
   seguito** in **Azione**.
2. L'elenco **Titoli riprodotti di seguito** mostra tutti i titoli del progetto, ciascuno con una casella da
   spuntare. Una nuova azione li ha tutti spuntati, nell'ordine del progetto; quelli spuntati sono numerati
   nell'ordine in cui verranno riprodotti.
3. Togli la spunta ai titoli che non vuoi. Per cambiare l'ordine, usa le frecce **Sposta su il titolo** e
   **Sposta giù il titolo**.

Sul disco:

* il primo titolo della sequenza parte subito, e ogni titolo è seguito dal successivo;
* dopo l'ultimo, il disco fa ciò che quel titolo dice in **Alla fine** (di solito, tornare al menu).
  L'impostazione **Alla fine** dei titoli precedenti non viene seguita durante la sequenza;
* un titolo avviato dal suo pulsante segue comunque il proprio **Alla fine**: scegli lì il menu se
  l'«episodio 3» da solo non deve continuare con l'episodio 4;
* le scelte di audio e sottotitoli dello stesso pulsante valgono per tutti i titoli della sequenza;
* nel [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa), un pulsante che resta nel titolo in
  riproduzione (un capitolo, o il suo inizio) fa proseguire la sequenza; un pulsante che avvia un altro video
  la interrompe.

Solo un pulsante può avviare una sequenza (non la fine di un titolo, né l'avvio del disco). Una sequenza
contiene almeno un titolo, e ogni titolo una volta sola. **Non provato su un lettore da salotto.**

I modelli **Serie**, **Matrimonio**, **Viaggio** e **Neonato** usano questa azione: ogni titolo torna al menu
alla sua fine, e un pulsante **Riproduci tutto** (**Tutto il viaggio** in Viaggio) li riproduce di seguito. Un
progetto creato da uno di questi modelli prima della 2.11.0 mantiene i titoli concatenati l'uno al successivo
con **Alla fine**: per cambiarlo, scegli il menu in ogni **Alla fine** e dai al pulsante questa azione.

### La lingua scelta viene ricordata

Quando un pulsante sceglie una traccia audio o dei sottotitoli, il disco lo ricorda: **ogni titolo
avviato in seguito** riproduce quella traccia, se ne ha una (con quel numero, o in quella lingua). Un
titolo che non ce l'ha riproduce la sua prima traccia audio, e i suoi sottotitoli **All'avvio**. Così
funziona un menu «Lingue»: lo spettatore sceglie una volta, e tutto il disco segue.

> [!NOTE]
> Con **Numero di traccia**, il disco ricorda un **numero**, non una lingua. Se la «traccia 2» è l'inglese
> in un titolo e un commento in un altro, lo spettatore otterrà il commento in quest'ultimo. Dai lo stesso
> ordine alle tracce di tutti i titoli, oppure [scegli per lingua](#scegliere-per-lingua).

### Scegliere per lingua

Novità della 2.11.0. Su un pulsante di un menu del disco, **Scegli la traccia audio** e **Scegli i
sottotitoli** hanno un'impostazione **Scegli per**:

* **Numero di traccia** (predefinito): la traccia con quel numero nella colonna **Disco**, come sopra;
* **Lingua**: l'elenco **Lingua** propone le lingue delle tracce audio, o dei sottotitoli, che i tuoi titoli
  mettono sul disco, ciascuna scritta nella propria lingua («Français», «English», «Deutsch»; una lingua
  scritta con un altro alfabeto è indicata nella lingua della finestra). **Scegli per** è disattivato quando
  nessuna traccia ha una lingua nota.

Ogni titolo riproduce allora la sua **prima** traccia in quella lingua, ovunque sia nell'elenco: quando un
titolo ne ha più di una, come un audio e un commento, controllane l'ordine. Un titolo senza tracce in quella
lingua riproduce la sua prima traccia audio, o mantiene i propri sottotitoli **All'avvio**. Le verifiche della
finestra **Compila il disco** nominano questi titoli (tranne le presentazioni di foto e i titoli senza alcun
audio o senza alcun sottotitolo) e quelli che hanno più tracce nella lingua; se tra più tracce di sottotitoli
la prima è forzata e ne segue una completa, dicono di spostare la completa sopra di essa, con le frecce della
sezione **Sottotitoli** della scheda **Titolo**. La scelta dura finché un altro pulsante non sceglie un numero,
**Disattivati** o un'altra lingua. **Non provato su un lettore da salotto.**

### Il pulsante Riprendi (sperimentale)

Novità della 2.11.0, **sperimentale: mai provato su un lettore da salotto**. **Riprendi la riproduzione**
riporta lo spettatore al video che ha lasciato per andare nei menu: mettilo per esempio su un pulsante del
menu principale.

* Un video è «lasciato» quando lo spettatore preme **Top Menu** mentre viene riprodotto, o un pulsante del
  suo menu a comparsa che porta a un menu. Muoversi tra i menu, o premere di nuovo **Top Menu**, non cambia
  nulla.
* Il pulsante riprende il video dov'era (un lettore può ripartire da un'immagine vicina), con l'audio e i
  sottotitoli che aveva. Se faceva parte di una sequenza di titoli, la sequenza continua.
* Viene ricordato solo l'ultimo video lasciato: avviarne un altro lo sostituisce. Senza un video da
  riprendere (quando il disco è appena partito, o dopo che il video è finito), il pulsante non fa nulla.
* L'audio o i sottotitoli che lo spettatore sceglie nel frattempo nei menu valgono per i video avviati in
  seguito: il video ripreso mantiene i propri.
* Solo i pulsanti dei menu del disco hanno questa azione: non quelli di un menu a comparsa. Non farne il
  pulsante predefinito del primo menu, perché all'avvio del disco non c'è niente da riprendere.

### Nel menu a comparsa di un titolo

I pulsanti di un [menu a comparsa](05-videos-and-titles.md#menu-a-comparsa) hanno le stesse azioni, con
qualche differenza:

* **Ogni pulsante chiude il menu.** Un pulsante senza azione fa solo questo: dove gli altri menu dicono
  **Nessuna azione**, qui c'è scritto **Chiudi il menu**.
* **Scegli la traccia audio** e **Scegli i sottotitoli** agiscono subito sul film, che continua. Le tracce
  sono quelle del titolo, in un elenco che ne dà i numeri e le lingue (qui non c'è la scelta per lingua). La
  scelta viene ricordata per i titoli avviati in seguito, come sopra. Se il titolo non ha più quella traccia,
  il pulsante lascia l'audio o i sottotitoli come sono, e le verifiche lo dicono.
* **Riproduci da un capitolo** dello stesso titolo ci va senza riavviare il film. Anche i capitoli sono in un
  elenco, con i loro nomi e i loro istanti. **Riproduci un titolo** dello stesso titolo torna al suo inizio,
  anche in questo caso senza uscire dal film (**Dall'inizio** nel menu già pronto).
* **Vai a un menu**, e **Riproduci un titolo** o **Riproduci da un capitolo** quando si tratta di un altro
  titolo, escono dal film, come fanno i pulsanti di qualsiasi menu. **Riproduci titoli di seguito** avvia la
  sua sequenza dal primo titolo.
* **Riprendi la riproduzione** non viene proposta: il film è ancora in riproduzione sotto il menu.
* **Niente immagine di un video.** Una [miniatura video](#le-miniature-video) viene masterizzata nello sfondo
  di un menu, e un menu a comparsa non ha sfondo: i suoi pulsanti non hanno la sezione **Miniatura video**. Un
  pulsante che ha già una miniatura (copiato da un altro menu, per esempio) mostra il simbolo di riproduzione,
  anche sul disco, e le verifiche lo dicono; scegli **(nessuna: solo testo)** in **Titolo di origine** per
  toglierla. Un'[immagine](#le-immagini-su-un-pulsante) e una [forma](#la-forma-di-un-pulsante) funzionano
  come su qualsiasi pulsante.

## Passare da un pulsante all'altro: la navigazione

Su un lettore, le frecce del telecomando vanno da un pulsante al successivo. Per ogni pulsante e ogni
freccia, BDStyler memorizza il pulsante a cui porta.

* **Calcola la navigazione del menu**, nella scheda **Navigazione** di un pulsante (o del menu, quando non
  c'è niente di selezionato), le calcola tutte a partire dalla posizione dei pulsanti: ↓ va al pulsante più
  vicino sotto, e così via. Rieseguila dopo aver spostato dei pulsanti. In una griglia di pulsanti, come
  una pagina di capitoli, ← e → passano anche dalla fine di una riga all'inizio della successiva, e
  dall'ultimo pulsante al primo; ← dal primo capitolo di una pagina porta a **Precedente** e →
  dall'ultimo a **Successivo**.
* Per cambiarne una a mano, la scheda **Navigazione** di un pulsante ha un elenco per direzione (**Su**,
  **Giù**, **Sinistra**, **Destra**); **(nessuno)** significa che quella freccia non fa niente.
* **Selezionato all'apertura del menu** rende questo pulsante quello evidenziato quando compare il menu
  (il **Pulsante predefinito** del menu).

**Visualizza › Collegamenti di navigazione** disegna frecce tra i pulsanti, e **Visualizza › Numeri dei
pulsanti** li numera, per controllare i percorsi a colpo d'occhio. Un pulsante mostrato troppo piccolo per il
suo numero non ne ha finché non ingrandisci la vista. Il controllo migliore è la
[simulazione](08-trying-the-disc.md): vai ovunque con le frecce.

Le verifiche della finestra **Compila il disco** ti avvisano di un pulsante che nessuna freccia raggiunge.

## Le miniature video

*Sperimentale, dalla 2.2.0: l'immagine viene masterizzata nel menu, e **nessun lettore l'ha ancora mostrata**.*

La sezione **Miniatura video** della scheda **Proprietà** riserva la parte alta di un pulsante a
un'immagine di un video: scegli un **Titolo di origine** e un **Istante**. Il pulsante mostra allora
quell'immagine al posto del simbolo di riproduzione, non appena BDStyler l'ha presa dal video (un attimo, in
background; nel frattempo compare il simbolo), nel menu che stai modificando e nelle immagini dei menu nel
riquadro laterale. Un pulsante che non mostra nessun video viene disegnato come prima.

* **Dove va.** L'immagine occupa il 62 % superiore di ciò che sta dentro il pulsante, e l'etichetta resta
  sotto (a meno che il [testo non sia separato dall'immagine](#il-testo-separato-dallimmagine)). **Riempie**
  la sua zona e ciò che sborda viene tagliato, quindi un pulsante largo e basso mostra una fascia del video:
  rendi il pulsante più alto per vederne di più. Segue il contorno del pulsante (i suoi angoli arrotondati,
  per un rettangolo).
* **L'etichetta** ha ciò che resta sotto l'immagine. Quando una riga delle sue lettere è più alta di così, le
  lettere sono disegnate più piccole, grandi quanto quello spazio permette, perché un'etichetta di una riga non
  venga tagliata: le lettere da 40 pixel di un pulsante nuovo, alto 90 pixel, sono disegnate a 22. La
  **Dimensione** del pulsante resta quella che hai impostato, e le lettere tornano a essere disegnate a quella
  dimensione quando il pulsante è abbastanza alto o non mostra un video. Quando sotto l'immagine c'è posto per
  meno di circa una riga e mezza delle lettere, come in un pulsante nuovo, di un'etichetta troppo lunga per una
  riga si vede solo la prima: accorciala o allarga il pulsante. Un pulsante di un'altra
  [forma](#la-forma-di-un-pulsante) ha le lettere di un rettangolo della sua dimensione, e la sua immagine fa
  loro posto.
* **L'istante** è quello di un'**immagine del video**, come per un capitolo: 20 secondi in un video di
  23,976 immagini al secondo sono l'immagine che compare a 20,020 s. Dopo la fine del video, viene presa
  l'ultima immagine (lo dicono le verifiche).
* **Sulle schede dei modelli**, l'immagine viene scelta quando il loro titolo riceve il video (a un
  decimo della durata, o un secondo dopo l'inizio del loro capitolo), e segue il loro capitolo se lo
  sposti, oppure prende l'immagine di ciò che la scheda riproduce quando le dai un altro capitolo o un altro
  video, a meno che tu non abbia scelto l'immagine.
* **Scegli sull'immagine…**, sotto l'istante, apre l'immagine del titolo di origine. Muoviti al suo interno
  come per i [capitoli](05-videos-and-titles.md#collocare-i-capitoli-sullimmagine) (cursore, tasti, **‹** e
  **›**), oppure digita un istante, poi fai clic su **Scegli questa immagine**. La scelta vale un solo passo
  per **Ctrl+Z**. Il pulsante è attenuato, con il motivo nel suggerimento, finché il pulsante non ha un titolo
  di origine il cui video è stato analizzato.
* **Quando viene presa dal video.** Per l'editor, non appena il menu viene mostrato o il pulsante cambia
  (quando ridimensioni un pulsante, BDStyler aspetta un attimo dopo che hai lasciato). Per il disco, quando
  fai clic su **Compila** ([Creare il disco](09-making-the-disc.md#compilare)), prima che i menu vengano
  disegnati.
* **Quando non c'è nessuna immagine.** Un video che manca, non ancora analizzato, o che ffmpeg non riesce a
  leggere, o un pulsante troppo piccolo per contenere un'immagine, mantiene il **simbolo di riproduzione**,
  nell'editor e sul disco, e le verifiche e il registro dicono perché. Anche un titolo che è uno slot
  vuoto è senza immagine.
* **Sul disco** l'immagine fa parte dello **sfondo** del menu, e la zona del pulsante viene ritagliata dalle
  tre immagini del pulsante, in modo che lo sfondo traspaia: l'immagine viene **compressa** con il menu e i
  suoi **colori sono leggermente alterati**, di più con un video che non porta indicazioni di colore. Con un
  [video dietro il menu](06-menus.md#un-video-dietro-un-menu), resta un'immagine fissa sopra il video in
  movimento. L'applicazione **Android** mostra il simbolo nel suo editor e prende le immagini quando compila.
  [I limiti](../../advanced-guide/10-compatibility-and-limits.md) sono elencati nella guida avanzata.

Una tua immagine fissa resta possibile: aggiungila come **Immagine** sotto il pulsante.

### Il testo separato dall'immagine

Dalla 2.8.0, il nome di un pulsante che mostra un video può stare **separato dall'immagine**, su una targhetta
tutta sua, e l'immagine occupa allora tutto il pulsante. Nella sezione **Miniatura video** della scheda
**Proprietà**, spunta **Testo separato dall'immagine** (compare solo per un pulsante che mostra un video), poi
scegli dove va la targhetta: **Sotto**, **A destra**, **A sinistra** o **Sopra**. La targhetta prende il suo
spazio dentro il pulsante quando ce n'è abbastanza; altrimenti viene messa accanto all'immagine, fuori dal
pulsante.

* **Spostare o ridimensionare solo il testo.** Fai clic sul pulsante, poi sulla sua targhetta: la cornice e le
  maniglie sono ora intorno al testo. Trascinalo, trascina una maniglia o usa i tasti freccia. **Esc** torna
  al pulsante, e **Canc** non elimina il testo da solo. Sotto **Area del testo**, **X**, **Y**, **↔** e **↕**
  ne danno la posizione e le dimensioni. Finché il testo non è selezionato, trascinando la targhetta si sposta
  tutto il pulsante.
* **Più pulsanti.** Selezionali: sotto **Testo dei pulsanti video**, le quattro posizioni e **Nel pulsante**
  valgono per tutti.
* **Rimettere il testo dentro.** Deseleziona la casella (con più pulsanti, premi **Nel pulsante**): il
  pulsante torna com'era prima che tu collocassi il testo, se nel frattempo non l'hai ridimensionato, non hai
  spostato il suo testo e non hai riaperto il progetto. Altrimenti prende l'area che la sua immagine e il
  suo testo coprono; se avevi spostato il testo lontano dall'immagine, l'immagine mantiene il suo riquadro.
* **L'aspetto.** La targhetta ha lo **Sfondo**, il **Bordo** e gli angoli arrotondati di ciascuno dei tre stati, ma
  non la loro immagine né la forma del pulsante; i suoi angoli non sono mai arrotondati più di 16 pixel, altrimenti il
  testo ne uscirebbe. Il testo è centrato, su più righe se necessario; le lettere si rimpiccioliscono per starci, fino
  a una dimensione piccola, e poi vengono tagliate. Un pulsante con l'etichetta vuota non ha targhetta.
* **Sul disco**, l'area del pulsante copre **sia** la sua immagine **sia** il suo testo. BDStyler si rifiuta
  di creare il disco se quell'area si sovrappone a un altro pulsante: allontanali.

**Genera il menu dei capitoli…** può creare i suoi pulsanti in questo modo: con le immagini del video sui pulsanti,
scegli **Sotto**, **A destra**, **A sinistra** o **Sopra** nel suo elenco **Testo dei pulsanti**
([capitoli](05-videos-and-titles.md#capitoli)).

## I pulsanti nascosti

Un pulsante la cui casella **Visibile** è deselezionata non viene mostrato né masterizzato. Le frecce
degli altri pulsanti che portavano a esso smettono allora di fare qualcosa: fai di nuovo clic su **Calcola
la navigazione del menu**. Le verifiche elencano ogni pulsante nascosto, nel caso uno sia stato nascosto
per errore.

Avanti: [Provare il disco sullo schermo](08-trying-the-disc.md).
