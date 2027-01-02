# 8. Provare il disco sullo schermo

Prima di passare un'ora a convertire video e di sprecare un disco vergine, prova il disco in BDStyler. La
**simulazione** fa funzionare i menu come farà un lettore: il pulsante evidenziato per primo, dove porta
ogni freccia, che cosa fa ogni pulsante, che cosa viene dopo la fine di ogni titolo e che cosa fa il tasto
**Top Menu**.

## Avviare e fermare

Premi **F5**, oppure fai clic su **Simulazione** in alto nella finestra.
L'editor smette di modificare: il menu mostrato diventa uno schermo televisivo, con il suo pulsante
predefinito evidenziato. Premi **Home** per partire dal menu principale, come fa il tasto **Top Menu**. Se
l'editor mostra il [menu a comparsa di un titolo](06-menus.md#il-menu-a-comparsa-di-un-titolo), quel titolo
viene riprodotto dall'inizio, con il suo menu aperto. Premi di nuovo **F5**, oppure fai clic su **Modifica**,
per tornare alla modifica.

## I tasti

| Tasto | Tasto del telecomando | Fa |
|---|---|---|
| ↑ ↓ ← → | frecce | spostano l'evidenziazione tra i pulsanti, come indica la navigazione |
| **Invio**, **Spazio** | OK | conferma il pulsante evidenziato: il suo aspetto **Attivato** lampeggia e poi avvengono le sue azioni |
| **Home** | Top Menu | torna al menu principale, da qualsiasi punto |
| **Pag giù** | Successivo | capitolo successivo del titolo in riproduzione |
| **Pag su** | Precedente | capitolo precedente del titolo in riproduzione |
| **Fine** | | in un menu con [qualcosa da fare alla fine](06-menus.md#cosa-segue-un-menu), lo fa; durante un titolo, salta alla sua fine, per vedere che cosa viene dopo (in una [sequenza di titoli](07-buttons.md#riprodurre-titoli-di-seguito), il successivo) |
| **P** | Pop-up | apre il menu a comparsa del titolo in riproduzione, sopra di esso, o lo chiude |

![La simulazione: il primo titolo, avviato dal menu e fermo al suo secondo capitolo, con i suoi capitoli, le tracce scelte e i tasti del telecomando](../../images/it/simulation.webp)

## Che cosa vedi

* **In un menu**: il menu come verrà masterizzato, con il pulsante evidenziato nel suo aspetto
  **Selezionato**.
* **Quando viene riprodotto un titolo**: il suo nome, il capitolo in corso e le tracce audio e di
  sottotitoli che il lettore userebbe, sopra una barra dei suoi capitoli. In una sequenza di titoli, la riga
  del capitolo dice anche quale è in riproduzione («di seguito: titolo 2 su 6»). Il video in sé non viene
  mostrato (né le foto di una presentazione), e il tempo non scorre: usa **Pag giù**, **Pag su** e **Fine**
  per muoverti nel titolo.
* **Quando il suo menu a comparsa è aperto**: il menu, sopra quella stessa schermata. Le frecce, **Invio** e
  il mouse agiscono sui suoi pulsanti, e ciascuno di essi lo chiude. Durante un titolo che non ha un menu a
  comparsa, **P** non fa niente, e la barra di stato lo dice.
* **La barra di stato** dice che cosa ha fatto ogni tasto, per esempio dove porta la fine di un titolo.

La simulazione segue il disco come BDStyler lo scriverà: la lingua scelta con un pulsante resta nei
titoli successivi, una sequenza di titoli passa dall'uno al successivo, **Riprendi la riproduzione** riprende
il video lasciato, la fine di un titolo porta dove dice la sua impostazione **Alla fine**, e il tasto
**Top Menu** funziona ovunque.

Se il progetto non può ancora diventare un disco (uno slot senza video, per esempio), la simulazione fa
comunque funzionare i menu, e la barra di stato dice che cosa blocca il resto.

## Che cosa controllare

Una buona prova, prima di ogni disco:

1. Ogni pulsante di ogni menu si raggiunge con le frecce, in un ordine che sembra naturale.
2. Il pulsante evidenziato all'apertura di ogni menu è quello che ti aspetti.
3. Ogni pulsante fa ciò che dice la sua etichetta: il titolo giusto, il capitolo giusto, la lingua
   giusta.
4. La fine di ogni titolo porta da qualche parte di sensato (di solito, di nuovo a un menu).
5. **Home** (Top Menu) torna al menu principale da un titolo e da ogni menu.
6. I testi si leggono bene e restano dentro le zone di sicurezza (**Visualizza › Zone di sicurezza**, nella
   barra di stato).
7. Durante ogni titolo che ha un menu a comparsa, **P** lo apre, i suoi pulsanti fanno ciò che dicono, e uno
   di essi riporta al menu principale.

La simulazione non riproduce i video (un [video dietro un menu](06-menus.md#un-video-dietro-un-menu) mostra
la sua prima immagine), né la musica dei menu, né i sottotitoli, e non può sapere come si comporterà un
lettore particolare. Parte dal menu aperto, quindi non riproduce nemmeno il titolo che avvia il disco
([Video e titoli](05-videos-and-titles.md#riproduzione)). Guardare il disco masterizzato sul tuo lettore
resta la prova finale.

Avanti: [Creare il disco](09-making-the-disc.md).
