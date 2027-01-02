# Guida dell'utente di BDStyler

Questa guida è per tutti e non dà nulla per scontato: hai dei video (un film, un matrimonio, una vacanza,
un concerto…) e vorresti un **disco Blu-ray** che un lettore da salotto legga, con un menu disegnato da
te (dalla 2.6.0, un disco così si può creare anche su un DVD, come esperimento:
[Dischi AVCHD su DVD](09-making-the-disc.md#dischi-avchd-su-dvd-sperimentale)). Non serve sapere come
funziona un Blu-ray all'interno: la guida spiega ogni parola la prima volta che compare, e il
[glossario](13-glossary-and-faq.md#glossario) le raccoglie tutte.

La guida segue **BDStyler 2.14**, la cui finestra, nuova nella 2.0, è la stessa su Windows, Linux e macOS
([la finestra](04-the-window.md) ne mostra le parti). La versione 2.1 crea gli stessi dischi della
versione 1.6, tranne che per gli effetti dei menu (contorni, ombre, sfumature, forme ruotate,
immagini traslucide) ([come ottenerla](02-installing.md#scaricare-bdstyler)). Il
[menu a comparsa di un titolo](05-videos-and-titles.md#menu-a-comparsa) è nuovo nella 2.4.0 (sperimentale).

Novità della 2.14.0: con **Audio originale**, una
[traccia TrueHD viene copiata](05-videos-and-titles.md#laudio-di-una-traccia-convertito-oppure-loriginale)
così com'è, Dolby Atmos compreso, con un core AC-3 che BDStyler le aggiunge (sperimentale, non provato su
nessun lettore).

Novità della 2.13.0: l'etichetta di un pulsante può avere [contorno e ombra](07-buttons.md#il-contorno-e-lombra-delletichetta),
un modello si può [applicare al progetto aperto](06-menus.md#dare-al-tuo-progetto-i-menu-di-un-modello), i
capitoli si possono [leggere da un file](05-videos-and-titles.md#file-di-capitoli) e un menu può
[fare qualcosa dopo un tempo scelto](06-menus.md#cosa-segue-un-menu) (sperimentale); **Sinistra** e **Destra**
passano anche da una riga di una griglia di pulsanti alla successiva. Niente delle novità della 2.13.0 è stato
provato su un lettore da salotto.

Novità della 2.12.0: [**Aggiungi uno slot vuoto**](05-videos-and-titles.md#aggiungere-uno-slot-vuoto) dà a
un progetto più slot video di quanti video abbia, per un modello tuo (provato solo con test automatici).

Novità della 2.11.0: un pulsante può [riprodurre titoli di seguito](07-buttons.md#riprodurre-titoli-di-seguito)
e [scegliere audio e sottotitoli per lingua](07-buttons.md#scegliere-per-lingua). Il
[pulsante Riprendi](07-buttons.md#il-pulsante-riprendi-sperimentale), le
[presentazioni di foto](05-videos-and-titles.md#presentazioni-di-foto-sperimentale) e
l'[importazione di un progetto di DVDStyler](04-the-window.md#importare-un-progetto-di-dvdstyler-sperimentale)
sono nuovi e sperimentali. Nessuna novità della 2.11.0 è stata provata su un lettore da salotto.
L'[editor Android](12-android.md) ha in più la selezione di più elementi, il copia e incolla, la simulazione
e i tuoi modelli, funzioni non ancora provate su un telefono o su un tablet.

Questa traduzione segue la [versione inglese](../en/README.md), che fa fede. Le schermate mostrano
l'interfaccia in inglese; i nomi dei pulsanti e dei menu sono riportati qui come BDStyler li mostra in
italiano.

> [!IMPORTANT]
> BDStyler è giovane. I suoi dischi vengono verificati da programmi indipendenti, ma **finora solo due
> lettori da salotto li hanno letti** (un LG BD350 e un Panasonic DP-UB150). Prima di masterizzare un disco
> importante, leggi
> [che cosa è stato provato](../../advanced-guide/10-compatibility-and-limits.md) (in inglese) e, se puoi,
> prova prima un [disco riscrivibile](10-burning.md#quale-disco-comprare).

## Indice

1. [Che cosa fa BDStyler](01-what-bdstyler-does.md): un disco con i menu, che cosa ti serve, le parole
   da conoscere.
2. [Installare BDStyler](02-installing.md): Windows, macOS, Linux e ffmpeg, di cui BDStyler ha bisogno.
3. [Il tuo primo disco, passo dopo passo](03-first-disc.md): dai tuoi video a un disco masterizzato, in
   una volta sola.
4. [La finestra](04-the-window.md): la barra degli strumenti, i riquadri, la vista File, ogni pulsante e
   l'importazione di un progetto di DVDStyler.
5. [Video e titoli](05-videos-and-titles.md): aggiungere video, il menu a comparsa di un titolo, capitoli,
   tracce audio, sottotitoli, presentazioni di foto.
6. [I menu](06-menus.md): sfondi, testi, immagini, forme, musica, colori, impaginazione.
7. [I pulsanti](07-buttons.md): che cosa fa un pulsante, il suo aspetto e come il telecomando passa
   dall'uno all'altro.
8. [Provare il disco sullo schermo](08-trying-the-disc.md): la simulazione del telecomando.
9. [Creare il disco](09-making-the-disc.md): compilare e verificare ciò che è stato creato.
10. [Masterizzare](10-burning.md): quali dischi comprare, il masterizzatore, come masterizzare senza
    rischi, più copie e come verificare un disco in seguito.
11. [Quando qualcosa non va](11-troubleshooting.md): i problemi comuni e le loro soluzioni.
12. [BDStyler su Android](12-android.md): un disco con i video del telefono e l'editor di progetti.
13. [Glossario e domande](13-glossary-and-faq.md).

## Altri documenti

* La [guida avanzata](../../advanced-guide/README.md) (in inglese) è per chi vuole sapere esattamente
  che cosa va sul disco, usare BDStyler dalla riga di comando o regolare ciò che l'interfaccia non mostra.
* Il [riferimento](../../reference/README.md) (in inglese) elenca ogni comando, scorciatoia da tastiera e
  messaggio delle verifiche.
* La [pagina iniziale della documentazione](../../README.md) elenca tutto il resto, compresi i documenti
  per gli sviluppatori.

## Convenzioni

* Le parole in **grassetto** sono ciò che vedi sullo schermo: un pulsante, una scheda, un menu, un campo.
* **File › Preferenze** significa: fai clic su **File**, in alto nella finestra, poi su **Preferenze**
  nell'elenco a sinistra della [vista File](04-the-window.md#la-vista-file). **Visualizza › Griglia**
  significa: fai clic su **Visualizza**, in basso nella finestra, poi su **Griglia**.
* Le scorciatoie da tastiera sono scritte per Windows e Linux (**Ctrl+S**). Su un Mac, usa **Cmd** (⌘)
  dove c'è scritto **Ctrl**.
