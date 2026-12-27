# 10. Grabar

Grabar escribe la imagen ISO en un disco virgen. BDStyler la graba por sí mismo, comprueba el disco
volviendo a leerlo entero y lo expulsa.

> [!IMPORTANT]
> La grabación de BDStyler se ha probado en **Windows**, con **una sola** grabadora (una LG BU40N externa
> USB) y discos de 25 GB. En macOS y Linux nunca se ha probado con una grabadora real: ahí quizá
> prefieras [la herramienta de grabación de tu sistema](#con-otro-programa). Grabar varias copias, grabar una
> carpeta y comprobar un disco después se han probado **solo con la grabadora simulada de las pruebas**,
> nunca con una grabadora real ni con un reproductor. Lo mismo ocurre con la grabación de **DVD**
> (experimental, desde la 2.6.0): **no se ha grabado ningún DVD en una grabadora real**.

## Qué disco comprar

| Disco | Se escribe | Sirve para |
|---|---|---|
| **BD-R** 25 GB | una vez, para siempre | el disco final: el más barato, lo leen todos los reproductores Blu-ray |
| **BD-RE** 25 GB | una y otra vez (primero se borra) | las pruebas: grabar, ver, corregir, volver a grabar en el mismo disco |
| BD-R o BD-RE de 50 GB («DL», dos capas) | | vídeos largos; BDStyler todavía no ha grabado ninguno |
| **DVD+R**, **DVD-R** 4,7 GB | una vez, para siempre | un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental) (AVCHD, experimental) |
| **DVD+RW**, **DVD-RW** 4,7 GB | una y otra vez | las pruebas de un disco en DVD |
| **DVD+R DL** 8,5 GB (dos capas) | una vez, para siempre | un DVD-9 (un DVD-R DL no se graba) |

* **Empieza con un BD-RE** mientras aprendes: un error no cuesta nada. Para un disco en DVD, empieza con un
  **DVD+RW** o un **DVD-RW**.
* Prefiere los BD-R normales a los «LTH» (que se venden más baratos, «Low To High»): algunos reproductores
  no los leen.
* Los discos con los que se ha probado BDStyler llevan el código de soporte `CMCMAG-BA5` (BD-R de 25 GB)
  y su equivalente BD-RE, fabricados por CMC Magnetics y vendidos con varias marcas.

## La grabadora

Cualquier grabadora de Blu-ray (una «unidad BD-RE», interna o USB) debería servir; una grabadora de DVD
no puede grabar Blu-ray. Para un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental),
sirve cualquier unidad que grabe DVD, ya sea una grabadora de DVD o de Blu-ray.

* Conecta una grabadora USB directamente al ordenador, no a través de un concentrador (hub), y con su
  propia fuente de alimentación si la tiene.
* En un portátil, conecta el cargador y asegúrate de que el ordenador no entrará en suspensión durante la
  grabación.

## La ventana Grabar el disco

Ábrela con **Grabar el disco…** al final de una compilación, o con **Grabar** en la barra de herramientas
(**Grabar una imagen ISO…**) o **Archivo › Grabar una imagen ISO** para grabar una imagen hecha antes. Para
grabar una carpeta del disco en lugar de una imagen, consulta [Grabar una carpeta](#grabar-una-carpeta).

![La ventana Grabar el disco durante la escritura: la grabadora y su BD-R virgen, la velocidad, la comprobación y la expulsión, el avance y el registro](../../images/es/burn-dialog.webp)

* **Imagen**: la imagen ISO que se va a grabar, y su tamaño.
* **Grabadora**: las grabadoras del ordenador. **Actualizar** vuelve a buscarlas, por ejemplo después de
  conectar una.
* **Disco**: lo que contiene la grabadora elegida, examinado cada dos segundos: pon un disco y la ventana
  lo ve sola. Dice si el disco se puede grabar y, si no, por qué.
* **Velocidad**: **Automática** es la velocidad más rápida hasta 2× en un disco Blu-ray y hasta 4× en un
  DVD, la más segura. Las demás son las que la grabadora anuncia para ese disco, contadas en el 1× de su
  clase (el de un DVD es de 1,385 MB/s, menos de un tercio del de un disco Blu-ray).
* **Copias**: cuántos discos grabar a partir de la imagen, de 1 a 99 (consulta [Grabar varias
  copias](#grabar-varias-copias)). Vale 1 cada vez que abres la ventana.
* **Comprobar el disco después de la grabación**: el disco se vuelve a leer entero y se compara con la
  imagen, byte a byte. Déjalo: es la única prueba de que el disco está bien.
* **Expulsar el disco al final**. Con varias copias, los discos entre dos copias siempre se expulsan; esta
  casilla es la elección para la última.

Bajo las opciones, **Herramienta del sistema…** entrega la imagen al programa de grabación de tu sistema
(consulta [Con otro programa](#con-otro-programa)) y **Comprobar un disco** vuelve a leer un disco que se
grabó antes (consulta [Comprobar un disco](#comprobar-un-disco)); abajo, **Grabar** inicia la grabación.

En una pantalla pequeña, la ventana se abre sin superar la pantalla, y si la pantalla no puede mostrar los
ajustes junto con el progreso, se ocultan mientras se graba o se comprueba un disco, para que el progreso,
el registro y los botones sigan a la vista; vuelven cuando termina.

### Elecciones recordadas

La ventana vuelve a encontrar tu **grabadora**, tu **velocidad** y la **expulsión** de la última
grabación: no las eliges en cada disco. Se guardan cuando empieza una grabación, junto con tus demás
[preferencias](../../advanced-guide/06-files-and-settings.md#preferences-settingsjson), en este ordenador
(nunca en el proyecto).

* Si esa grabadora no está conectada hoy, la ventana elige la primera y no olvida lo recordado: solo se
  sustituye cuando grabas con otra grabadora.
* Una velocidad que el disco no ofrece se muestra como **Automática**, y se vuelve a pedir en cuanto un
  disco la ofrece.
* **Comprobar el disco después de la grabación** *no* se recuerda: se marca cada vez. Un BD-R o un DVD±R se
  escribe una sola vez, y la relectura es la única prueba de que está bien, así que no debe quedar
  desmarcada por descuido de un disco al siguiente. Desmarcarla dura solo lo que la ventana abierta.
* La [línea de comandos](../../advanced-guide/07-command-line.md#burn-burn-an-image) usa las elecciones recordadas
  solo con `--saved-settings`, para que un script haga lo mismo cada vez mientras no las pida.

Haz clic en **Grabar**. BDStyler toma la grabadora (los demás programas no pueden usarla mientras tanto),
escribe la imagen, cierra un BD-R o un DVD±R, vuelve a leer todo el disco y lo expulsa.

* El primer megabyte puede tardar medio minuto: la grabadora ajusta su láser al disco.
* A 2×, un BD-R de 25 GB lleno tarda unos 45 minutos en escribirse, y después la comprobación lo vuelve a
  leer. Un BD-RE se escribe más o menos a la mitad de velocidad.
* **Detener la grabación** la detiene. Un disco de una sola grabación (BD-R, DVD±R) cuya escritura había
  empezado se pierde; uno regrabable (BD-RE, DVD±RW) se puede volver a grabar. En un DVD-R, detenerla
  después de que la grabadora haya reservado el espacio del disco, antes de que se escriba nada, puede
  dejarlo inservible, y la ventana lo dice.
* BDStyler se niega a cerrarse mientras se graba un disco, o mientras se comprueba un disco.

La ventana termina con **Terminado.**, **Error.** (y el motivo, en el registro) o **Detenido.**. **Grabar
otro disco** vuelve a grabar la misma imagen en un disco nuevo.

Una grabación lleva su tiempo, y quizá ya estés en otra ventana: BDStyler llama tu atención cuando
termina una grabación o una comprobación, y cuando te espera, para un disco o para que des tu permiso
antes de borrar uno (en Windows, su botón parpadea en la barra de tareas).

### Un BD-RE

* Un BD-RE nuevo primero se **formatea**, rápidamente, y luego se graba.
* Un BD-RE que contiene algo solo se borra con tu acuerdo: BDStyler pregunta **¿Borrar el disco?**,
  indicando lo que contiene el disco.

### Un DVD (experimental)

Desde la 2.6.0, BDStyler también graba DVD, para un [disco en
DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental): un proyecto cuyo **Disco** es **DVD-5 AVCHD** o
**DVD-9 AVCHD**.

> [!WARNING]
> No se ha grabado ningún DVD con BDStyler en una grabadora real: la parte de DVD solo se ha probado con la
> grabadora simulada de las pruebas. Haz tu primer intento con un **DVD+RW** o un **DVD-RW**.

* **Los discos**: los **DVD+R**, **DVD+R DL** y **DVD-R** se graban una vez y se cierran; los **DVD+RW** y
  **DVD-RW** se pueden volver a grabar. Un DVD-9 necesita un **DVD+R DL**: BDStyler no graba DVD-R DL,
  DVD-RAM, DVD+RW DL ni CD (en macOS, donde no ve el disco, no puede rechazarlos).
* **DVD regrabables**: un DVD+RW nuevo se formatea mientras se graba. Un DVD+RW que contiene datos se
  sobrescribe, y un DVD-RW que contiene datos se borra primero (un borrado rápido), en ambos casos solo con
  tu acuerdo (**¿Borrar el disco?**). Un DVD-RW virgen se graba como un DVD-R.
* El disco se vuelve a leer y se compara con la imagen, como un disco Blu-ray.
* **La imagen de un disco Blu-ray grabada en un DVD no es un disco AVCHD**, y la mayoría de los
  reproductores no la leerán. La ventana pregunta antes (**¿Un Blu-ray en un DVD?**, **¿Grabar de todos
  modos?**), y la línea de comandos muestra la misma advertencia y sigue. En macOS, donde BDStyler no puede
  ver el disco, no avisa. Para poner un disco en un DVD, compila un proyecto cuyo disco sea un DVD-5 o un
  DVD-9.
* En macOS graba `hdiutil`, como en el caso del Blu-ray; nunca se ha probado con un DVD, y
  **Automática** le pide allí 2×, también en un DVD.

### Por qué 2×

Las grabadoras anuncian velocidades de 4×, 6× o más. Con la grabadora y los discos con los que se ha
probado BDStyler, la velocidad máxima (6×) cerraba mal los discos, y tres BD-R a los que se pidió 4×
fueron rechazados en su primerísimo sector y se perdieron. Por eso, desde la versión 1.0, BDStyler graba
como mucho a 2×, salvo que elijas otra velocidad. Elige una más alta solo si sabes que tus discos y tu
grabadora la soportan. (En un DVD, **Automática** llega hasta 4×, una velocidad que BDStyler nunca ha
probado.)

## Grabar varias copias

Pon en **Copias** el número de discos que quieres y haz clic en **Grabar**. BDStyler graba el primero, lo
comprueba (si la casilla está marcada) y lo **expulsa**, y luego dice **Inserta el disco siguiente: copia
2 de 3** y espera. Saca el disco grabado, pon uno virgen y cierra la bandeja: la grabación empieza **sola**,
con la misma velocidad y las mismas opciones, y así hasta la última copia. El título de la ventana dice qué
copia se está grabando, y el registro anota cada una. Al final, la ventana dice **3 copias grabadas.**

Si la grabadora no ha podido abrir su bandeja, la ventana dice en su lugar **Retira el disco grabado e
inserta el siguiente**: saca el disco a mano.

Mientras espera, el botón **Grabar la copia 2 de 3** está gris y el botón **Detener la serie** renuncia a
las copias que quedan (las que ya se han grabado están bien). Cerrar la ventana hace lo mismo, sin ninguna
pregunta, ya que no se está escribiendo nada.

### Cómo sabe BDStyler que has cambiado el disco

Una grabadora nunca dice «este es otro disco». BDStyler la mira cada dos segundos, y toma un disco por la
copia siguiente solo cuando tiene una **prueba** de que el disco se ha cambiado desde que se grabó el
último:

* se ha visto la grabadora **vacía** (bandeja abierta, o sin disco) en algún momento desde entonces; o
* el disco es de **otra marca** que el que acaba de grabarse (su código de soporte es distinto).

Así, el disco que acaba de grabarse y que vuelves a poner enseguida nunca se vuelve a grabar por error: un
disco cerrado (BD-R, DVD±R) se rechaza por ya grabado, y uno regrabable, como un BD-RE (que se podría
borrar), se deja en paz, con el texto **El disco de la grabadora no se ha cambiado**. Abre la bandeja, saca
el disco y pon el siguiente.

De esto se desprenden tres límites:

* Si cambias el disco en menos de dos segundos por otro de la **misma marca**, BDStyler no ha visto la
  bandeja abierta y no lo sabe: dice **El disco de la grabadora no se ha cambiado** hasta que haya visto la
  grabadora vacía. Abre la bandeja, espera un momento y ciérrala sobre el disco nuevo.
* **Un disco regrabable (BD-RE, DVD±RW) que sacas y vuelves a poner cuenta como otro disco**: su bandeja se
  ha visto abierta, y nada en el disco dice que contiene la copia que acaba de grabarse. Entonces se vuelve
  a escribir con la misma imagen, después de la pregunta habitual **¿Borrar el disco?**. Cuida de no volver
  a poner el mismo.
* Por un disco regrabable que contiene datos se pregunta, como en cualquier grabación: responde **No** y
  BDStyler deja el disco en paz y sigue esperando otro; no vuelve a preguntar por el mismo disco, solo por
  uno que haya estado fuera de la grabadora y haya vuelto.

Las demás reglas de una serie:

* Una copia que **falla** (la comprobación encuentra una diferencia, la grabadora deja de responder, el
  disco no se puede cerrar) termina la serie, y la ventana dice **Copias grabadas: 1 de 3**. El disco
  siguiente no se graba solo: eliges tú qué hacer. Un disco que la grabadora no ha podido cerrar no cuenta
  como copia.
* **Detener la grabación** durante una copia también termina la serie.
* La carpeta del disco se escribe como imagen ISO **una sola vez**, para la primera copia, y se conserva
  para las siguientes; se borra cuando la serie termina, sea cual sea el final (consulta [Grabar una
  carpeta](#grabar-una-carpeta)).
* Tu grabadora, tu velocidad y tu expulsión se recuerdan a partir de la **primera** copia, como en una
  grabación única: la expulsión que una serie impone entre dos copias no es lo que se guarda. El número de
  copias no se recuerda.
* **Comprobar un disco** no se ofrece mientras la serie espera su disco siguiente.
* **macOS**: el sistema no dice qué es el disco, así que BDStyler no puede ver que se ha cambiado.
  **Copias** está en gris ahí: graba los discos uno a uno, con **Grabar otro disco**.
* Esto se ha probado solo con la grabadora simulada, no con una real.

Desde la línea de comandos,
[`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#--copies-several-discs-in-a-row)
hace lo mismo, y se detiene en la primera copia que falla. [El motor de
grabación](../../advanced-guide/09-burning-engine.md#between-two-copies) explica por qué el código de
soporte solo no basta.

## Comprobar un disco

**Comprobar un disco** lee el disco que hay en la grabadora desde su primer sector y lo compara con la
imagen, byte a byte, como la comprobación con la que termina una grabación. **No se escribe nada en el
disco.** Úsalo para volver a mirar un disco, días después, en otra grabadora, o cuando grabaste sin marcar
**Comprobar el disco después de la grabación**.

El botón está disponible cuando la ventana contiene una **imagen ISO** y la grabadora contiene un disco
que tiene algo: un BD-R o un DVD±R que se grabó, o un disco regrabable (BD-RE, DVD±RW) que no está vacío.
Si no, está gris, y su información emergente dice por qué:

| Qué contiene la grabadora | Por qué el botón está gris |
|---|---|
| un disco virgen | no hay nada que comprobar |
| ningún disco, o un disco que todavía no está listo | pon el disco, o espera: la grabadora lo está mirando |
| un disco de otra clase (un CD, un DVD-RAM, un DVD-R DL…) | BDStyler graba y comprueba solo BD-R, BD-RE, DVD±R (también DVD+R DL) y DVD±RW |
| una carpeta del disco en lugar de una imagen | la imagen que se grabó se borra cuando termina la grabación, y una imagen escrita de nuevo más tarde no es idéntica a la primera (cada una lleva la hora a la que se hizo, al segundo): compara un disco con la imagen ISO, o marca **Comprobar el disco después de la grabación** |
| macOS | macOS no lee un disco sin grabarlo |
| una serie que espera su disco siguiente | el botón está oculto: el disco siguiente es el que hay que grabar |

Mientras comprueba, el avance muestra lo que se lee, **Detener la comprobación** la detiene **al
instante**, sin ninguna pregunta ya que no hay nada en juego, y cerrar la ventana hace lo mismo. BDStyler
se niega a cerrarse mientras se comprueba un disco, y mientras tanto no se mira la grabadora de ninguna
otra manera. Al final:

* **Disco comprobado: es idéntico a la imagen.** El disco se expulsa si **Expulsar el disco al final**
  está marcada; entonces ya no está en la grabadora.
* Una **diferencia** se nombra con su sector (**El disco grabado difiere de la imagen en el sector 10**):
  el disco no se expulsa, se queda ahí para que lo mires. Un disco que no se puede leer dice dónde.
* Un **disco regrabable** (BD-RE, DVD±RW) se compara solo en la longitud de la imagen, sea lo que sea lo
  demás que contenga, y el veredicto lo dice: **Disco comprobado: la imagen (1,80 GB) está idéntica en el
  disco, que contiene 23,65 GB; el resto no se ha comparado.** Las mismas palabras se usan para cualquier
  disco que contiene más que su imagen (aparte del relleno del último bloque): solo se ha probado la imagen,
  no lo que viene después.

Una comprobación no cambia ninguna de tus elecciones recordadas. Es la misma comprobación que [`bdstyler-cli
burn --verify-only`](../../advanced-guide/07-command-line.md#--verify-only-check-a-disc-without-burning) y,
como ella, se ha probado solo con la grabadora simulada.

## Grabar una carpeta

Una carpeta del disco, la que contiene `BDMV` (la carpeta de una compilación, o cualquier carpeta de disco
hecha de otra manera), se puede grabar sin su imagen ISO: **Grabar** en la barra de herramientas (**Grabar
una carpeta de disco…**) o **Archivo › Grabar una carpeta de disco** pide la carpeta, y **Grabar el
disco…** al final de una compilación que no ha hecho ninguna imagen ISO graba la carpeta del disco que
acaba de escribir. Una carpeta que no contiene `BDMV` se rechaza, y la ventana lo dice.

La ventana es la misma, con **Carpeta:** en lugar de **Imagen:** y el tamaño de la carpeta. Detrás,
BDStyler hace una cosa más:

1. Escribe la **imagen ISO** de la carpeta, en un directorio temporal (`bdstyler-image-…`) junto a la
   carpeta si ese disco tiene sitio, o si no en la carpeta temporal del sistema. La grabadora todavía no
   se toca, y **Detener la grabación** detiene también esta parte.
2. Graba esa imagen, y vuelve a leer el disco, como con cualquier imagen.
3. **Borra la imagen**, sea cual sea el final: terminado, error o detenido. Si no se puede borrar un
   archivo (un antivirus puede retenerlo un momento en Windows), la ventana lo nombra para que lo borres.

Lo que conviene saber:

* **Espacio en disco y tiempo.** La imagen es tan grande como lo que contiene el disco, hasta 25 GB (o 50;
  4,7 u 8,5 GB en un DVD): el disco duro necesita ese espacio durante la grabación, y para un disco lleno
  escribir la imagen lleva minutos antes de que empiece la grabadora. La ventana dice cuánto espacio falta,
  si no hay suficiente.
* **Lo que prueba la comprobación.** La relectura compara el disco con *esa imagen*: prueba la grabación,
  como con una imagen. Las imágenes que BDStyler escribe a partir de la misma carpeta en momentos
  distintos no son idénticas (cada una lleva la hora a la que se hizo, al segundo), así que la carpeta no
  se puede volver a comparar con un disco después, y **un disco grabado a partir de una carpeta no se
  puede comprobar más tarde**: **Comprobar un disco** está gris para una carpeta, y `bdstyler-cli burn
  --verify-only` toma una imagen. Para conservar el medio de comprobar un disco más tarde, compila con su
  imagen ISO y conserva la imagen.
* **Un disco regrabable que contiene algo.** BDStyler pregunta antes de borrarlo, *antes* de escribir la
  imagen. Cuando la imagen está lista, vuelve a mirar el disco: si entretanto se ha puesto otro disco, no
  escribe nada y lo dice; empieza de nuevo.
* **Grabar otro disco** vuelve a escribir la imagen para el disco siguiente: dos discos grabados así
  llevan los mismos archivos, pero no son necesariamente idénticos byte a byte (la imagen lleva la hora a
  la que se hizo). Para varias copias de una misma imagen, pon **Copias**, o usa
  [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#a-disc-folder-instead-of-an-image):
  la imagen se escribe una sola vez, para la primera copia, y se borra cuando la serie termina.
* **Herramienta del sistema…** está desactivada para una carpeta, ya que las herramientas del sistema
  toman una imagen. Compila con la imagen ISO, o ejecuta `bdstyler-cli burn --system-tool FOLDER`, que
  escribe la imagen junto a la carpeta y la conserva para la herramienta: la borras tú después.
* BDStyler se niega a cerrarse mientras se escribe la imagen, como mientras se graba o se comprueba un
  disco.
* Esto se ha probado solo con la unidad simulada: **todavía no se ha grabado ningún disco a partir de una
  carpeta con una grabadora real**, y ninguno se ha probado en un reproductor.

## Con otro programa

* **Herramienta del sistema…**, en la ventana, abre la herramienta de grabación de tu sistema con la
  imagen: la **Grabadora de imágenes de disco de Windows** en Windows, **Brasero**, **K3b** o **Xfburn**
  en Linux y, en macOS, una ventana del Terminal que graba en cuanto hay un disco en la unidad (BDStyler
  pregunta antes). Después sigues la grabación en esa herramienta.
* Cualquier programa de grabación que grabe imágenes ISO en discos Blu-ray (o en DVD, para un disco en DVD)
  también sirve: la imagen ISO es una imagen estándar.

## Después de grabar

* **Escribe en el disco** con un rotulador hecho para discos. No le pegues una etiqueta de papel: puede
  desequilibrar el disco en el reproductor.
* **Pruébalo en tu reproductor** antes de grabar copias: los menús, cada botón, los capítulos, los
  idiomas, los subtítulos, la tecla **Top Menu**.
* **Cuenta al proyecto BDStyler cómo ha ido**, bien o mal, con la marca y el modelo del reproductor:
  consulta [Obtener ayuda](11-troubleshooting.md#obtener-ayuda). Cada informe sobre un reproductor nuevo
  ayuda.

Siguiente: [Cuando algo va mal](11-troubleshooting.md).
