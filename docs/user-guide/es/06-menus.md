# 6. Los menús

Un menú es una pantalla del disco: un fondo y, encima, textos, imágenes, formas y botones. Lo diseñas
como una diapositiva: hacer clic, arrastrar, escribir. Este capítulo lo cubre todo salvo los botones, que
tienen [su propio capítulo](07-buttons.md).

## Gestionar los menús

* **Nuevo menú**, en la barra de herramientas (o el botón **+** y la tarjeta **Nuevo menú** de los menús,
  en el panel izquierdo), añade un menú vacío.
* Haz clic derecho en un menú del panel izquierdo para **Abrir**, **Renombrar…** o **Eliminar** ese menú
  (**F2** y **Supr** renombran y eliminan el menú seleccionado).
* **Duplicar** (desde la 2.3.0), en ese mismo menú del clic derecho (o **Ctrl+D** nada más hacer clic en el menú
  en el panel izquierdo), hace una copia del menú justo después de él, con un número detrás de su nombre
  (**Capítulos (2)**). La copia tiene todo lo que tiene el menú: fondo, música, guías, elementos y grupos,
  botones, su navegación y el botón predeterminado. Un botón que lleva a su propio menú lleva a la copia; los
  demás enlaces no cambian, y nada lleva a la copia hasta que la elijas para un botón o para el [final de un
  título](05-videos-and-titles.md#reproducción). El menú principal sigue siendo el mismo, y **Ctrl+Z** quita la
  copia. La [búsqueda de comandos](04-the-window.md#la-barra-de-título) ofrece el comando como **Duplicar el
  menú**. La copia de una página de un menú de capítulos es un menú corriente: **Actualizar el menú de
  capítulos** no la toca.
* **Establecer como menú principal**, en ese mismo menú del clic derecho, lo convierte en el **menú
  principal**: el que el disco muestra al iniciarse (salvo que un título inicie el disco:
  [Vídeos y títulos](05-videos-and-titles.md#reproducción)), el que vuelve a mostrar la tecla **Top
  Menu** del mando y al que lleva «volver al menú principal». El menú principal lleva una ★ en el panel
  izquierdo. Un disco siempre tiene uno: el primer menú, salvo que elijas otro.
* **Cambiar el orden de los menús** (desde la 2.3.0): arrastra la imagen de un menú a otro sitio en el panel
  izquierdo, o elige **Subir** y **Bajar** en su menú del clic derecho (**Subir el menú** y **Bajar el menú** en
  la [búsqueda de comandos](04-the-window.md#la-barra-de-título)). Nada más hacer clic en un menú del panel
  izquierdo, **Ctrl+↑** o **Ctrl+←** lo acerca un puesto al principio, y **Ctrl+↓** o **Ctrl+→** un puesto al
  final. Nada más cambia: el menú principal sigue siendo el mismo, cada botón lleva adonde llevaba y **Ctrl+Z**
  devuelve los menús a su sitio. En el disco, el menú principal va primero y luego los demás en este orden.

Un disco puede tener todos los menús que quieras: uno para los capítulos, otro para los idiomas, otro para
los extras… Los botones llevan de uno a otro.

El menú que la tecla **Pop-up** del mando abre sobre una película no es uno de estos: pertenece a su título
([más abajo](#el-menú-emergente-de-un-título)).

**Las páginas de un menú de capítulos.** Cuando un título tiene muchos capítulos, **Generar el menú de capítulos…**
(bajo los capítulos, en la pestaña **Título**, [Vídeos y títulos](05-videos-and-titles.md#capítulos)) crea las
páginas por ti, desde la 2.2.0: cada una es un menú propio, llamado «Página 1 — *Título*», «Página 2 — *Título*»…
(el número va primero para que el panel izquierdo, que corta un nombre largo por el final, siga distinguiendo las
páginas), con un botón para cada capítulo y, debajo, **Anterior**, **Volver** y **Siguiente** (sin **Volver**
cuando las páginas son el menú del disco). Son menús como los demás, y puedes abrirlos y cambiarlos como quieras.
Lo que conviene saber de ellos (todavía no probados en un reproductor):

* Se añaden después de tu último menú, con el aspecto del menú principal: su fondo, sus botones y su fuente,
  copiados. **La música de un menú no se copia**, porque cada página es un clip propio. Un
  [vídeo de fondo](#un-vídeo-de-fondo) del menú principal sí se copia, y cada página tiene entonces un clip propio
  con ese vídeo, que ocupa espacio en el disco (el cuadro de diálogo **Generar** dice cuánto).
* **Con Volver, nada lleva a la primera página**: coloca un botón con la acción **Ir a un menú** hacia ella en el
  menú donde la quieras ([Los botones](07-buttons.md)). Con páginas que son el menú del disco no hay nada que
  colocar: la primera es el menú principal ([Vídeos y títulos](05-videos-and-titles.md#capítulos)).
* Cuando los capítulos cambian, **Actualizar el menú de capítulos** pone al día los botones que hizo BDStyler, añade o
  quita páginas al final, y respeta tus cambios: decoraciones, textos, fondos, los botones que hiciste y el menú al que
  lleva **Volver**. Un botón que reproduce un capítulo del título, o que va a la página anterior o a la siguiente,
  cuenta como hecho por BDStyler aunque lo hayas hecho tú, y uno cuya etiqueta cambiaste recupera el nombre de su
  capítulo. Cada botón conserva el sitio de su nombre (dentro del botón, o aparte: debajo, a la derecha, a la izquierda
  o encima de la imagen), y un botón nuevo toma el del primer botón de capítulo. El número de columnas y de filas no
  puede cambiar al actualizar: elimina las páginas y genéralas de nuevo.
* Si eliminas una página a mano, **Actualizar el menú de capítulos** la rehace, y los botones que llevaban a ella
  apuntan a las páginas que quedan. Un botón tuyo que llevaba a una página que una actualización quita no apunta
  después a nada: apúntalo a otra página.
* Si eliminas el título, sus páginas se quedan, con botones que no llevan a ninguna parte: elimínalas como
  cualquier menú. Las páginas que son el menú del disco, en cambio, se van con su título, y las páginas de
  alrededor se unen (una página a la que añadiste un botón que lleva a otro sitio se queda). Una plantilla que
  haces a partir de un proyecto conserva sus páginas: cuando haya un vídeo en cada hueco, ponlas al día con
  **Actualizar el menú de capítulos**.
* Las imágenes del vídeo en los botones son un experimento (el cuadro de diálogo **Generar** tiene una casilla para
  ellas). Con ellas, su lista **Texto de los botones** (desde la 2.10.0) dice dónde va el nombre de cada capítulo: **Dentro del botón**,
  debajo de la imagen, para empezar, o **Debajo**, **A la derecha**, **A la izquierda** o **Encima** de la imagen, en
  una placa aparte ([el texto separado de la imagen](07-buttons.md#el-texto-separado-de-la-imagen)). La imagen y su
  placa llenan el sitio del botón: con el nombre a la derecha o a la izquierda, la imagen es más pequeña y conserva sus
  proporciones, y el nombre ocupa varias líneas si hace falta; con el nombre debajo o encima, la imagen conserva la
  anchura del botón y muestra una franja ancha del vídeo, como dentro del botón. Cuando una cuadrícula densa o un borde
  ancho de los botones no dejan sitio para ello (la imagen quedaría reducida a una fina tira, o la placa sería demasiado
  estrecha), los nombres se quedan dentro de los botones, y el cuadro de diálogo lo indica. Cuando hay nombres largos,
  las letras de los nombres de capítulo se hacen más pequeñas, igual en todas las páginas, para que quepan en las placas
  (debajo y encima, como mucho en una quinta parte para tus propios nombres); un nombre muy largo, o uno largo con 4 o 5 columnas, puede quedar
  cortado igualmente, con «…», a veces más corto en una placa que dentro del botón. Si después actualizas el menú, se
  conserva ese tamaño. Un botón de una página es como cualquier otro para la **Paleta de colores**, que cambia sus
  colores junto con los de los demás menús.

## Las propiedades de un menú

Haz clic en una parte vacía del menú (o pulsa **Esc**): la pestaña **Propiedades** del panel derecho
muestra el propio menú, en secciones: **Menú**, **Fondo**, **Música** e **Información**.

* **Nombre**: el nombre del menú en BDStyler. El espectador no lo ve.
* **Resolución**: el tamaño del menú, que es **el tamaño del disco**: 1920 × 1080 en un disco normal,
  1280 × 720 en un **disco 720p** (un formato experimental, probado solo en parte en un único reproductor, a 50 imágenes por segundo únicamente: consulta
  [Crear el disco](09-making-the-disc.md)). Se muestra, no se elige. Un menú de otro tamaño (un proyecto
  hecho para otro disco, o con una versión antigua de BDStyler) lo dice en rojo bajo el tamaño, y no se
  puede grabar hasta que se convierta: pulsa **Convertir al formato del disco**. El menú toma el tamaño
  del disco, y sus elementos, sus textos, sus bordes, los contornos y las sombras de sus efectos, y tus
  guías se mueven y se redimensionan en la misma proporción, en un solo paso para **Ctrl+Z**. Un menú de
  1280 × 720 convertido a 1920 × 1080 y de vuelta puede acabar con un píxel de diferencia aquí y allá;
  **Ctrl+Z** es la vuelta exacta. Cambiar el formato de vídeo del disco convierte todos sus menús a la
  vez.
* **Botón predeterminado**: el botón resaltado cuando aparece el menú; **(primer botón)** significa el
  primer botón del menú.
* **Al final de su duración** (desde la 2.13.0, experimental): lo que hace el reproductor cuando el menú ha
  estado en pantalla durante su duración ([Lo que sigue a un menú](#lo-que-sigue-a-un-menú)).
* **Duración del menú** (desde la 2.8.0), solo en un menú con música, con un vídeo de fondo o con algo que
  hacer al final: cuánto dura su clip en el disco, o cuánto sigue el menú en pantalla
  ([La duración de un menú](#la-duración-de-un-menú)).
* **Fondo** y **Música**: ver más abajo.
* **Información**: cuántos elementos y botones tiene el menú, la plantilla del proyecto y la
  [comprobación Blu-ray](04-the-window.md#el-panel-propiedades).

## El fondo

El fondo está en la sección **Fondo** de las propiedades del menú (o haz clic en la fila **Fondo**, al pie
de la [lista de capas](#capas)), donde **Tipo** ofrece:

* **Color liso**: un solo color para todo el menú.
* **Imagen fija**: una imagen (PNG, JPEG, BMP, GIF, WebP o TIFF), con un **Ajuste**:
  * **Rellenar (recortar)**: la imagen llena el menú; lo que sobresale de la forma 16:9 se corta.
  * **Ajustar dentro**: se muestra la imagen entera, con el color de fondo alrededor si su forma no es
    16:9.
  * **Estirar**: la imagen se estira hasta el menú, deformada si hace falta.
* **Vídeo en bucle** (desde la 2.8.0): un vídeo se reproduce detrás del menú, una y otra vez. También tiene un
  **Ajuste**. Consulta [Un vídeo de fondo](#un-vídeo-de-fondo).

Mejor resultado: una imagen de 1920 × 1080 píxeles, o más grande, con la forma 16:9.

### Un vídeo de fondo

Elige **Vídeo en bucle** en **Tipo** y luego selecciona el archivo con el botón **…** de la fila **Vídeo** (MKV,
MP4, MOV, AVI, M2TS, MTS, TS, M4V, WMV; los demás archivos, con «Todos los archivos»). Los botones, los textos y
las imágenes del menú quedan por encima del vídeo. **Ajuste** adapta el vídeo al menú como hace con una imagen:
**Rellenar (recortar)**, **Ajustar dentro** (el color de fondo se ve alrededor) o **Estirar**. Un archivo que
BDStyler no puede leer, o que no contiene ningún vídeo, se rechaza, y el menú no cambia.

> [!WARNING]
> **Un vídeo de fondo en un menú es experimental: nunca se ha probado en un reproductor.** Pruébalo primero en un
> disco regrabable.

* **El sonido del vídeo no se oye.** Un menú solo reproduce su [música](#la-música); sin música, es silencioso.
* El vídeo se reproduce **en bucle** mientras se muestra el menú. Se repite para llenar la
  [duración del menú](#la-duración-de-un-menú), y se corta si es más largo.
* El editor, las imágenes de los menús en el panel izquierdo y la [simulación](08-trying-the-disc.md) muestran solo
  la **primera imagen** del vídeo.
* Al crear el disco, cada menú con vídeo recibe un clip propio, hecho a partir del vídeo. Esto tarda unos minutos
  por cada menú, y el clip ocupa **espacio en el disco**: como máximo unos 450 MB para un clip de cinco minutos en
  un disco Blu-ray. Bajo los campos, BDStyler dice cuánto dura el clip de este menú y cuánto ocupa como máximo. Una
  **Duración del menú** más corta da un clip mucho más pequeño.
* Si el archivo se mueve, se renombra o se elimina, BDStyler se niega a crear el disco hasta que lo elijas de
  nuevo. Mientras no se haya elegido ningún vídeo, se usa el color de fondo.
* Un proyecto hecho con una versión anterior que ya tenía un vídeo en bucle ahora lo pone en el disco.
* Un menú emergente no tiene fondo: no tiene vídeo.

## La música

Un menú puede reproducir música mientras se muestra. En la sección **Música** de las propiedades del menú,
**Elegir…** toma un archivo de sonido (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Quitar**
lo retira; un menú sin música es silencioso.

La música suena en bucle mientras se muestra el menú. Una música corta se repite seguida hasta durar al
menos cinco minutos, salvo que elijas una [duración para el menú](#la-duración-de-un-menú).

Desde la 2.8.0, **Fundido de entrada** y **Fundido de salida**, que aparecen una vez elegida una música, hacen que
el volumen de la música suba al principio del menú y baje al final, durante 0 a 60 segundos (0: sin fundido). Cada
uno se aplica
**una sola vez a todo el clip**, no en cada repetición de la música: el fundido de salida llega justo antes de que
el reproductor vuelva a empezar el menú. Un fundido más largo que el clip se acorta. Cambiar la música conserva
los fundidos.

> [!WARNING]
> **La música de los menús es experimental.** La han reproducido dos reproductores. En el primero, cada vez
> que la música volvía a empezar la pantalla se ponía negra unos segundos y el resaltado volvía al primer
> botón. La versión 1.0 cambió la forma en que el disco lo gestiona: en el segundo, con un disco de la
> versión 1.0, no ocurrió ninguna de las dos cosas; el primero no se ha vuelto a probar. Pruébala primero
> en un disco regrabable.

## La duración de un menú

Un menú con música, o con un vídeo de fondo, es una pequeña película que el reproductor vuelve a empezar cuando
termina. Eso puede mostrar un breve momento en negro. Desde la 2.8.0, **Duración del menú**, en la sección
**Menú**, decide cuánto dura la película:

* **Automática (≥ 5 min)**, el valor inicial: al menos cinco minutos, para que el menú vuelva a empezar pocas
  veces. La música se reproduce entera, tantas veces como haga falta; si además hay un vídeo, el menú dura al menos
  lo que dura el vídeo (hasta 10 minutos). Con un vídeo y sin música, el vídeo se reproduce entero, tantas veces
  como haga falta; si dura más de 10 minutos, se corta ahí.
* Una duración que tú elijas, de 5 segundos a 1 hora: la música y el vídeo se repiten, o se cortan, para llenarla
  exactamente.

Una duración corta hace que el disco ocupe menos y se cree antes, pero el menú vuelve a empezar más a menudo.
Un menú fijo (sin música ni vídeo) no es una película de este tipo: solo tiene ese campo cuando se elige algo
para [su final](#lo-que-sigue-a-un-menú). Un menú emergente no lo tiene nunca.

## Lo que sigue a un menú

Desde la 2.13.0, **Al final de su duración**, en la sección **Menú** de las propiedades de un menú, decide lo que
hace el reproductor cuando el menú ha estado en pantalla durante su duración:

* **El menú vuelve a empezar** (un menú con música o vídeo) o **El menú sigue en pantalla** (un menú fijo): el
  valor inicial, lo que hacía un disco hasta ahora;
* **Detener la reproducción**: ya no se reproduce nada;
* **Reproducir «…»**: un título del disco, por ejemplo la película, que así empieza sola si nadie elige;
* **Volver al menú principal**, o **Menú «…»**: otro menú.

**Duración del menú** dice entonces al cabo de cuánto. Un menú fijo muestra ese campo una vez elegido un final:
60 segundos al principio, de 5 segundos a 1 hora. Un menú con música o vídeo conserva su duración; en
**Automática (≥ 5 min)**, el final no llega hasta pasados al menos cinco minutos.

> [!WARNING]
> **Experimental: nunca probado en un reproductor.** Pruébalo primero en un disco regrabable.

* El tiempo se cuenta desde que aparece el menú. Pasar de un botón a otro no lo reinicia: a quien todavía esté
  leyendo el menú se le saca de él cuando se cumple. Volver a mostrar el menú sí lo reinicia.
* Para que no se llegue al final a mano, el disco pide al reproductor que rechace el capítulo siguiente, el
  avance rápido y el salto a un instante mientras se muestra un menú así. Un reproductor puede aun así terminar
  antes un menú fijo, por ejemplo con su tecla de **Reproducción**.
* Un final que reproduce un título lo reproduce solo, incluso después de **Reproducir todo**. Un botón
  [**Reanudar la reproducción**](07-buttons.md#el-botón-de-reanudar-experimental) ya no sabe entonces dónde
  estaba la película. Un final que muestra otro menú lo conserva.
* La [simulación](08-trying-the-disc.md) no cuenta el tiempo: pulsa **Fin** en un menú para ver lo que le sigue.

## Añadir elementos

Los botones del grupo **Añadir** de la barra de herramientas añaden:

| Elemento | Qué es | Atajo |
|---|---|---|
| **Texto** | una línea o un párrafo de texto | **T** |
| **Imagen** | un archivo de imagen: un logotipo, una foto, un dibujo con transparencia (PNG) | |
| **Forma** | una forma de color: Rectángulo, Elipse, Triángulo, Rombo, Pentágono, Hexágono, Octógono, Estrella, Corazón, Flecha, Galón, Paralelogramo, Cruz, Banderola, Bocadillo | |
| **Botón** | algo que el espectador puede validar: consulta [Los botones](07-buttons.md) | **B** |

El elemento nuevo aparece en el centro de la parte del menú que ves, seleccionado: sus propiedades están a
la derecha. También puedes arrastrar una imagen desde tu gestor de archivos y soltarla sobre el menú: se
convierte en una imagen del menú.

## Seleccionar, mover, cambiar el tamaño

* **Haz clic** en un elemento para seleccionarlo. **Ctrl**+clic, o **Mayús**+clic, añade un elemento a la
  selección, o lo quita. **Ctrl+A** lo selecciona todo, elementos bloqueados incluidos; **Esc** no
  selecciona nada.
* **Arrastra un rectángulo** desde una parte vacía del menú para seleccionar todos los elementos que
  toque; con **Ctrl** o **Mayús** pulsada, se añaden a la selección. El rectángulo también puede empezar
  sobre un elemento [bloqueado](#visible-y-bloqueado), como una imagen de fondo o el marco de algunas
  plantillas, y no selecciona los elementos bloqueados: **Supr** no los elimina después. La única
  excepción es un elemento bloqueado de un [grupo](#agrupar) que tiene también elementos sin bloquear: va
  con su grupo cuando el rectángulo toca uno de ellos, y ningún rectángulo empieza sobre él.
* **Arrastra** un elemento seleccionado para moverlo. Las **flechas del teclado** lo mueven un píxel,
  **Mayús**+flechas diez.
* **Arrastra un tirador** (los cuadritos alrededor de la selección) para cambiar su tamaño. Con varios elementos
  seleccionados, consulta
  [Cambiar el tamaño de varios elementos a la vez](#cambiar-el-tamaño-de-varios-elementos-a-la-vez).
* **Supr** elimina la selección.
* **Haz doble clic** en un elemento para ir a su campo principal en la pestaña **Propiedades** (el texto de
  un texto, la etiqueta de un botón). En un elemento de un [grupo](#agrupar), también lo saca de su grupo.

### Posiciones exactas

La sección **Posición** de la pestaña **Propiedades** da la posición (**X**, **Y**: la esquina superior
izquierda, en píxeles, desde la esquina superior izquierda del menú) y el tamaño (**↔** ancho, **↕** alto)
del elemento. Escribe los números para una composición exacta. El menú mide 1920 × 1080 píxeles (1280 × 720
en un disco 720p: el tamaño del menú es el del disco). La sección de encima, que lleva el nombre de la clase
de elemento (**Texto**, **Imagen**, **Forma** o **Botón**), contiene su **Nombre**, que es solo para ti.

### Cambiar el tamaño de varios elementos a la vez

Desde la 2.8.0, cuando están seleccionados dos elementos o más que no están bloqueados (o un grupo), los rodea un
marco discontinuo con ocho tiradores. Arrastra un tirador para cambiar el tamaño de todos a la vez: conservan su
disposición entre sí.

* Una **esquina** conserva las proporciones mientras **Conservar las proporciones** (más abajo) está marcada, como
  al principio; si mantienes pulsada **Mayús**, ocurre lo contrario. Un **lado** estira en una sola dirección.
* La esquina o el lado opuestos se quedan en su sitio, y los bordes que se mueven
  [son atraídos](#cuadrícula-magnetismo-y-zonas-seguras) por las líneas del menú. Un elemento que estaba dentro del
  menú se queda dentro, y ningún lado de más de 16 píxeles se vuelve más corto que eso.
* Una forma girada con un ángulo que no es un múltiplo de 90 grados obliga a toda la selección a conservar sus
  proporciones. Un elemento bloqueado se queda como está; un elemento oculto de un grupo cuyo tamaño se cambia
  entero sigue a su grupo.
* Un botón de vídeo cuyo texto está [separado de la imagen](07-buttons.md#el-texto-separado-de-la-imagen) cambia de
  tamaño con su texto.
* Un solo **Ctrl+Z** deshace todo el cambio de tamaño.

En la pestaña **Propiedades**, con varios elementos seleccionados, **Zona de la selección** da la caja que los
rodea a todos: **X**, **Y**, **↔** (ancho) y **↕** (alto). Escribe **X** o **Y** para mover los elementos juntos, y
**↔** o **↕** para cambiar su tamaño desde la esquina superior izquierda. Dos casillas deciden cómo, para los campos
y para los tiradores:

* **Conservar las proporciones**, marcada al principio: el ancho y el alto cambian juntos.
* **Redimensionar también los textos**, sin marcar al principio: las letras, los bordes, las esquinas redondeadas,
  los contornos y las sombras también cambian de tamaño, según el menor de los dos factores. Sin ella, conservan su
  tamaño.

BDStyler no conserva las dos casillas una vez cerrada la ventana.

### El estilo de varios elementos a la vez

Desde la 2.10.0, con varios elementos seleccionados, la pestaña **Estilo** los ajusta juntos. Tiene las secciones de cada tipo
de elemento de la selección: **Fuente** para los textos y los botones, **Apariencia (3 estados)** para los
botones, **Contorno** para los textos y los botones, **Relleno y contorno** y **Degradado** para las formas,
**Sombra** para los textos, las formas y los botones, **Opacidad** para las imágenes. En un botón, **Contorno** y
**Sombra** son los [de su etiqueta](07-buttons.md#el-contorno-y-la-sombra-de-la-etiqueta). Una sección que solo afecta a
botones se llama **Contorno del texto** o **Sombra del texto**. Cuando algo solo afecta a una parte de los
elementos, una línea **Se aplica a:** dice cuáles.

* Donde los elementos difieren, un campo muestra **(varios)**, un color enseña los suyos uno al lado del otro y
  una casilla queda marcada a medias. Nada cambia mientras no cambies tú un campo.
* El valor que das se aplica a todos los elementos que tienen ese ajuste, también los bloqueados;
  un solo **Ctrl+Z** lo deshace.
* En un campo numérico con **(varios)**, las flechas suben o bajan cada elemento desde su propio número, y un
  número que escribas se da a todos.
* La imagen que eliges para un botón se da a todos los botones seleccionados; **×** la quita de todos.

### Visible y bloqueado

* **Visible**: desmárcalo para ocultar un elemento. Un elemento oculto no se muestra en el editor ni se
  graba. Útil para probar una variante sin borrar nada. Un elemento oculto
  ya no se puede seleccionar en el menú: para mostrarlo de nuevo, haz clic en su ojo en la [lista de
  capas](#capas).
* **Bloqueado**: un elemento bloqueado no se puede mover ni redimensionar por error, por ejemplo una
  imagen de fondo.

El ojo y el candado de la [lista de capas](#capas) hacen lo mismo, sin seleccionar el elemento.

## Organizar

### Alinear y distribuir

**Alinear**, en la barra de herramientas (o en el menú del clic derecho), abre la lista:

* **Alinear a la izquierda**, **Centrar horizontalmente**, **Alinear a la derecha**;
* **Alinear arriba**, **Centrar verticalmente**, **Alinear abajo**;
* **Distribuir horizontalmente**, **Distribuir verticalmente**: espacios iguales entre tres elementos o
  más; los dos elementos de los extremos no se mueven.

Las alineaciones se aplican a toda la selección. Un elemento solo se alinea con el menú: **Centrar
horizontalmente** lo pone en el centro de la pantalla.

### Apilar

Los elementos están unos encima de otros, el último añadido arriba. Para cambiarlo, usa los botones **Al
frente**, **Al fondo**, **Adelante** y **Atrás** de la barra de herramientas, o el menú del clic derecho,
que da sus nombres completos:

| Comando | Atajo |
|---|---|
| **Traer al frente** | **Ctrl+Mayús+]** |
| **Traer adelante** (un paso) | **Ctrl+]** |
| **Enviar atrás** (un paso) | **Ctrl+[** |
| **Enviar al fondo** | **Ctrl+Mayús+[** |

También puedes arrastrar una fila de la [lista de capas](#capas) al lugar que quieras en la pila.

### Agrupar

Selecciona dos elementos o más y pulsa **Ctrl+G** (o el botón **Agrupar** de la barra de herramientas, o
clic derecho) para hacer de ellos un **grupo**. Los elementos de un grupo se tratan como uno solo:

* un clic en uno de ellos, o un rectángulo de selección que toque uno no bloqueado, selecciona todo el
  grupo, elementos bloqueados incluidos; **Ctrl**+clic (o **Mayús**+clic) en uno de ellos añade todo el
  grupo a la selección, o lo quita de ella;
* arrastrar o usar las flechas del teclado mueve el grupo como un bloque;
* los comandos de apilamiento (**Traer al frente**…) mueven todo el grupo y mantienen juntos sus
  elementos: nunca se cuela otro elemento en medio de un grupo;
* **Duplicar** y **Pegar** un grupo entero hacen un grupo nuevo propio; la copia de un solo elemento de un
  grupo no se une a ningún grupo.

Para trabajar con un elemento de un grupo sin salir de él, haz **doble clic** en él: el elemento se saca
de la selección, y mover, redimensionar o las propiedades se aplican solo a él, hasta que selecciones otra
cosa (el grupo vuelve entonces a ser uno solo). Si agrupas de nuevo elementos que ya pertenecen a grupos,
se reúnen en un solo grupo.

**Ctrl+Mayús+G** (**Desagrupar**) deshace los grupos de la selección: los elementos se quedan donde están,
seleccionados. Los dos comandos son un paso de **Deshacer**.

Un elemento **oculto** de un grupo sigue al grupo cuando este se mueve entero, de modo que al mostrarlo
de nuevo lo encuentres en su sitio; se queda donde está cuando solo se mueve o se redimensiona un
elemento. Un elemento **bloqueado** se queda donde está cuando el grupo se mueve, y los demás se mueven
a su alrededor: para mover un grupo que contiene un elemento bloqueado, agarra otro elemento del grupo
(agarrar el bloqueado no mueve nada).

Los grupos se guardan en el archivo del proyecto y no hacen nada en el disco: no se graban.

### Cuadrícula, magnetismo y zonas seguras

Con el botón **Ver**, abajo en la ventana:

* **Cuadrícula** (**Ctrl+'**) dibuja una cuadrícula sobre el menú, para alinear a ojo. Cuando alejas el
  zoom tanto que sus líneas quedarían a menos de 6 píxeles de la pantalla, no se dibujan, pero la
  cuadrícula sigue funcionando.
* **Paso de la cuadrícula** es la separación entre dos líneas de la cuadrícula, y el paso del magnetismo:
  **5**, **10** (el valor inicial), **20** o **40** píxeles del menú. Se aplica a todos los menús abiertos y
  se recuerda para los siguientes y para las próximas sesiones (es una preferencia, no forma parte del
  proyecto).
* **Magnetismo**: mientras mueves o redimensionas un elemento, lo atrae lo que hay en el menú, y la
  cuadrícula donde no hay nada cerca (más abajo).
* **Zonas seguras**: dos marcos. Algunos televisores cortan los bordes de la imagen: mantén los botones
  dentro del marco exterior (el 93 % de la pantalla, la zona de «acción») y los textos dentro del interior
  (el 90 %, la zona de «título»).

**Qué atrae a un elemento.** Cuando el elemento que mueves llega a menos de **6 píxeles de la pantalla**
de una línea, salta a ella, y una **línea rosa** que cruza el menú muestra sobre qué se apoya, hasta que
sueltas el ratón. Seis píxeles de la pantalla, no del menú: la sensación es la misma con cualquier zoom
(al 50 % son 12 píxeles del menú, al 200 % son 3). Las líneas son:

* el **borde izquierdo, el centro y el borde derecho** de los demás elementos, y su borde superior, su
  centro y su borde inferior (un borde izquierdo va tanto a un borde derecho como a otro borde izquierdo);
* las mismas líneas del **marco del menú**: sus bordes y sus dos líneas centrales;
* las **zonas seguras**, solo mientras se muestran;
* las **guías** del menú, solo mientras se muestran las [reglas](#reglas-y-guías).

Cada dirección va por su cuenta: un elemento puede encontrar una línea en un sentido y ninguna en el otro.
Donde hay varias líneas al alcance, gana la más cercana. Donde no hay ninguna, el elemento cae en la
**cuadrícula**. Un elemento **bloqueado** atrae a los demás (está en la pantalla y es una buena
referencia); uno **oculto** no. El elemento que mueves, o los que mueves con él, nunca se atraen a sí
mismos. Un elemento siempre se queda dentro del marco.

Cuando **redimensionas**, el borde que arrastras es atraído de la misma manera (por las líneas, transversales
o longitudinales, que puede alcanzar) y muestra su línea rosa; los demás bordes se quedan donde están.

**Varios elementos a la vez.** Una selección, o un grupo, se mueve como **una sola caja**: la caja que
contiene todos los elementos es lo que se atrae (a una línea, o a la cuadrícula) y lo que se mantiene
dentro del marco, y cada elemento se mueve la misma distancia. Cuando esa caja es más grande que el menú
(una forma puede salirse del menú), se coloca contra el borde superior o izquierdo del menú, pero no más
allá de lo que permiten las comprobaciones: un elemento que aceptan cuando pulsas el ratón no se rechaza
después de arrastrar. Los elementos conservan su disposición entre sí, aunque no estén en la cuadrícula.
Un elemento **bloqueado** de la selección se queda donde está y no forma parte de la caja.

Con el **Magnetismo** desactivado todo se apaga: ninguna línea, ninguna cuadrícula, el elemento va donde
está el ratón (sigue sin poder salir del marco). Las flechas del teclado no cambian.

Nada de esto se graba: solo te ayudan en el editor.

### Reglas y guías

**Ver › Reglas y guías** (**Ctrl+R**) muestra una **regla** a lo largo de la parte de arriba y otra a la
izquierda del menú. Están graduadas en píxeles del menú, con un número de vez en cuando que depende del
zoom (cada 100 píxeles al 50 %, cada 50 al 100 %…), y una marca en cada una sigue al ratón. La parte más
clara de una regla es el menú. Las reglas se aplican a todos los menús abiertos, también a los que abras
después; no se recuerdan para la próxima sesión (empiezan ocultas) y desaparecen durante la
**simulación**, que reproduce el menú, y vuelven con ella.

Una **guía** es una línea que cruza todo el menú y que colocas a mano para alinear cosas: se dibuja en
cian sobre el menú, y atrae a los elementos que mueves (consulta [más
arriba](#cuadrícula-magnetismo-y-zonas-seguras)). Hay dos clases, **horizontales** y **verticales**, tantas
como quieras en cada menú.

* **Hacer una guía**: pulsa el ratón sobre una regla y arrastra hacia fuera. Una guía horizontal sale de
  la regla de arriba, una vertical de la regla de la izquierda. Mientras arrastras, la guía sigue al ratón
  y su posición, en píxeles del menú, se escribe a su lado. Suelta el ratón sobre el menú para hacerla.
  **Esc** renuncia. Una guía soltada de nuevo sobre la regla, o fuera del menú, no se hace.
* **Dónde cae**: en la **cuadrícula** mientras el magnetismo está activado (al paso de la cuadrícula), en
  el píxel que hay bajo el ratón cuando está desactivado. Dos guías de una misma dirección nunca están en
  el mismo sitio.
* **Mover una guía**: pulsa el ratón sobre ella, a menos de 3 píxeles de la pantalla (igual con cualquier
  zoom), y arrastra; el puntero muestra que la tienes agarrada. Sigue la cuadrícula de la misma manera.
  Una guía va antes que los elementos que cruza: pulsar sobre ella no los selecciona ni los mueve. La
  excepción es el **tirador de tamaño** de un elemento seleccionado: conserva el ratón, para que una guía
  a lo largo del borde de un elemento no le quite sus tiradores.
* **Quitar una guía**: arrástrala de vuelta a una regla, o fuera del menú, y suéltala.
* **Borrar guías** (**Ver › Borrar guías**) quita todas las guías del menú en que estás. Está atenuado
  mientras ese menú no tiene guías y durante la simulación.

Cada guía hecha, movida, quitada o borrada es un paso de **Deshacer** propio. Mientras las reglas están
ocultas, las guías ni se dibujan ni se manejan y no atraen nada; al mostrar de nuevo las reglas, vuelven.
Una guía que queda fuera del marco del menú (después de cambiar la resolución) se conserva, pero no se
dibuja y no atrae nada.

Las guías pertenecen a su menú: se guardan en el archivo del proyecto, se copian con un menú y las
recupera **Deshacer**. No hacen nada en el disco: no se graban. El [editor de
Android](../../advanced-guide/11-android.md) las conserva en el proyecto, sin mostrarlas ni editarlas.

## Capas

La **lista de capas** muestra los elementos del menú abierto en una sola lista, el que está delante
arriba: se lee como la pila de elementos del menú, de delante hacia atrás. Está en el panel izquierdo, bajo
los menús y los títulos; muéstrala u ocúltala con **Ver › Panel de capas**. Sigue el menú que muestra el
editor.

Cada fila tiene el símbolo de la clase de elemento (botón, texto, imagen o forma), su nombre, un **ojo** y
un **candado**. Un elemento que no tiene nombre propio se llama como lo que muestra: la etiqueta de un
botón, la primera línea de un texto, el archivo de una imagen, la forma de una forma. El botón del embudo,
encima de la lista, deja solo las filas cuyo nombre o tipo contiene lo que escribes (**Esc** cierra el
campo). La última fila, **Fondo**, abre los [ajustes del fondo](#el-fondo).

* **Seleccionar**: haz clic en una fila para seleccionar el elemento en el menú; **Ctrl**+clic añade una
  fila a la selección o la quita, **Mayús**+clic selecciona las filas entre dos clics. La selección del
  menú también se muestra en la lista, así que las dos coinciden, también después de **Agrupar**,
  **Desagrupar** o **Deshacer**. La única fila que se puede seleccionar sin que el menú la siga es la de
  un elemento oculto (el menú no puede seleccionarlo): se queda resaltada hasta que se muestra de nuevo, y
  entonces el resaltado desaparece, ya que no hay nada seleccionado en el menú.
* **Ojo**: haz clic en él para ocultar el elemento o mostrarlo de nuevo. Un elemento oculto se ve
  atenuado en la lista, y la lista es el camino de vuelta a él, ya que un elemento oculto no se puede
  seleccionar en el menú. Al pasar el ratón por el ojo se lee lo que hará el clic.
* **Candado**: haz clic en él para bloquear el elemento o desbloquearlo, como con **Bloqueado** en las
  propiedades.
* **Renombrar**: haz doble clic en un nombre, o selecciona la fila y pulsa **F2**; escribe el nombre nuevo
  y pulsa **Intro** (**Esc** renuncia). Dejar el nombre vacío devuelve al elemento el nombre que muestra
  por sí mismo. El nombre es solo para ti: no se graba.
* **Reordenar**: arrastra una fila entre otras dos; una línea muestra dónde caerá. Selecciona antes
  varias filas para moverlas juntas; conservan su orden. Soltado justo al final de la lista, un elemento pasa
  al fondo.
* **Duplicar y eliminar**: los dos botones de la cabecera de la lista, antes del embudo, duplican o
  eliminan los elementos seleccionados, como **Ctrl+D** y **Supr** en el menú. Un clic derecho en la lista
  abre los comandos del menú: cortar, copiar, pegar, duplicar, eliminar, seleccionar todo, alinear,
  agrupar, desagrupar, el lugar en la pila, ocultar o mostrar, y bloquear o desbloquear. Un elemento oculto
  también se vuelve a mostrar así: selecciona antes su fila.

Cada cambio hecho en la lista es un paso de **Deshacer** propio, como el mismo cambio hecho en el menú.

Un [grupo](#agrupar) es una fila con sus elementos debajo (ábrela o ciérrala con la flecha). El ojo y el
candado de la fila del grupo se aplican a todos los elementos del grupo; cuando los elementos difieren,
muestran medio símbolo, y un clic entonces los oculta o los bloquea todos. Una fila de grupo se selecciona
en el menú entera y no se puede renombrar. En la lista, los elementos se mueven entre sí y los elementos
de un grupo se quedan en él: soltar un elemento entre los elementos de un grupo, o un elemento de un grupo
fuera de él, se rechaza (la línea no se muestra). **Agrupar** y **Desagrupar** son las maneras de cambiar
quién está en un grupo.

La lista no está disponible (está atenuada) durante la simulación. Las capas son solo una ayuda del editor:
lo que se graba es el menú tal como lo da la lista.

## Copiar, pegar, duplicar

* **Ctrl+C**, **Ctrl+X** y **Ctrl+V** copian, cortan y pegan elementos, dentro de un menú, de un menú a
  otro, e incluso entre dos proyectos abiertos en dos ventanas de BDStyler.
* **Ctrl+D** duplica la selección, un poco desplazada. Un [grupo](#agrupar) duplicado o pegado es un
  grupo nuevo, separado del original.
* Todo se puede deshacer con **Ctrl+Z**, tantas veces como quieras, y rehacer con **Ctrl+Y**.

## Los textos

Un texto tiene su **Contenido** en la pestaña **Propiedades** y su aspecto en la pestaña **Estilo**:

* **Contenido**: el texto en sí; **Intro** empieza una línea nueva, y **Tab** pasa al campo siguiente en
  lugar de escribir una tabulación.
* **Fuente**, **Tamaño**, **Negrita**, **Cursiva**.
* **Color**: haz clic en la muestra para elegir un color, con su opacidad.
* **Alineación**: **Izquierda**, **Centrado** o **Derecha**, dentro del marco del texto. El texto empieza
  en la parte superior de su marco.
* **Contorno** y **Grosor del contorno**: un trazo del color elegido alrededor de cada letra, de 0 a 50
  píxeles; con 0 no hay contorno. Un contorno oscuro mantiene legible un texto claro sobre cualquier foto.
* **Sombra**: márcala para poner una [sombra](#las-sombras) bajo el texto.

Las fuentes son las de tu ordenador. El menú se dibuja como imágenes al crear el disco, así que el
reproductor no necesita ninguna fuente; pero un proyecto abierto en otro ordenador que no tiene la fuente
muestra otra.

## Las imágenes

**Archivo** y **Ajuste** están en la pestaña **Propiedades**, **Opacidad** en la pestaña **Estilo**:

* **Archivo**: la imagen, con el botón **…** para buscarla. Las imágenes con transparencia (PNG) la
  conservan.
* **Ajuste**: **Rellenar (recortar)**, **Ajustar dentro** o **Estirar**, como en el fondo.
* **Opacidad**: de 0 a 100 %. Al 100 % la imagen se muestra tal cual; por debajo, lo que hay bajo ella se
  ve a través, para una marca de agua o una foto que no debe llamar la atención; al 0 % no se dibuja en
  absoluto.

## Las formas

**Tipo** y **Rotación** están en la pestaña **Propiedades**, y el resto en la pestaña **Estilo**:

* **Tipo**: una de las quince formas.
* **Rotación**: cualquier ángulo de 0 a 359 grados, en el sentido de las agujas del reloj, para apuntar
  una flecha en otra dirección o inclinar una estrella. Consulta [Girar una forma](#girar-una-forma).
* **Relleno**: el color del interior, con su opacidad: un rectángulo oscuro semitransparente detrás de un
  texto lo hace legible sobre cualquier foto.
* **Contorno** y **Grosor**: el borde.
* **Radio de las esquinas**: esquinas redondeadas, para rectángulos y bocadillos.
* **Degradado**: márcalo para que el interior de la forma vaya del color de **Relleno** al **Color
  final**, opacidad incluida (un degradado hacia un color transparente se desvanece). **Ángulo del
  degradado** da su dirección, de 0 a 359 grados: con 0° va de izquierda a derecha, con 90° de arriba
  abajo, con 180° de derecha a izquierda. El degradado gira con la forma, y el borde conserva su propio
  color.
* **Sombra**: márcala para poner una [sombra](#las-sombras) bajo la forma.

### Girar una forma

Una forma gira alrededor del centro de su caja, el rectángulo que dan **X**, **Y**, **Ancho** y **Alto**.
La caja en sí no gira, así que una forma girada puede salirse de ella; lo que se sale del menú se recorta
en el disco, aunque el editor lo muestra alrededor del menú. El marco y los tiradores de la selección
giran con la forma: arrastra un tirador para cambiar el tamaño de la forma a lo largo de sus propios
lados.

Un **cuarto de vuelta** (90 o 270 grados) se trata por la caja que la forma llena entonces, una caja
ancha convertida en alta: esa caja es la que muestran entonces **X**, **Y**, **Ancho** y **Alto**, la que
se queda dentro del menú (contra su borde superior o izquierdo cuando es más grande que el menú), la que
se atrae, y por la que se guían los comandos de **Alinear**. Con cualquier otro ángulo todo eso se guía
por la caja de la forma antes de girar, y un cambio de tamaño no es atraído por las líneas del menú.

Con un ángulo así, una forma larga no siempre puede llevarse hasta un borde del menú: un rectángulo largo
y fino girado 80 grados se detiene mucho antes de los bordes izquierdo y derecho, porque la caja que se
queda dentro del menú es la de antes de girar. Por la misma razón, cuando esa caja toca un borde del menú,
algunos tiradores no agrandan la forma, ni siquiera en el lado opuesto: aleja primero la forma del borde.
Cambiar el ángulo nunca mueve una forma: si entonces se sale del menú, se recorta ahí, y el disco se puede
crear igualmente.

Los rectángulos y las elipses giran como las demás formas. En un proyecto hecho con una versión anterior
de BDStyler, las formas se ven como se veían: la que estaba girada un cuarto de vuelta está en el
mismo sitio, y un rectángulo o una elipse, que entonces no giraban, vuelve a tener su rotación en 0.

## Las sombras

Un texto, una forma o la etiqueta de un botón puede proyectar una sombra: su propia silueta en un solo color,
desplazada y desenfocada, dibujada debajo. Marca **Sombra** en sus propiedades y luego ajusta:

* **Color de la sombra**: el color de la sombra, con su opacidad. Al principio una sombra es negra, al
  60 %.
* **Desplazamiento X** y **Desplazamiento Y**: cuánto se mueve la sombra hacia la derecha y hacia abajo,
  de −200 a 200 píxeles. Un número negativo la mueve hacia la izquierda o hacia arriba; 0 y 0 la dejan
  justo debajo del elemento, donde un desenfoque la convierte en un halo.
* **Desenfoque**: a lo largo de cuántos píxeles se difumina el borde de la sombra, de 0 a 50; con 0 el
  borde es nítido.

La sombra de un texto o de una etiqueta sigue sus letras, con su contorno si lo tienen; la sombra de una forma
sigue la forma tal como está girada, borde incluido. Una sombra se ve a través de un elemento que no es opaco.

La sombra y el contorno de un texto o de una forma se dibujan alrededor de su elemento: pueden salirse de su
marco, y del menú, donde se recortan. No cuentan cuando el elemento se mueve, se atrae o se alinea, y un clic
sobre ellos no lo selecciona. Como el resto del menú, forman parte de su imagen de fondo, a todo color. Los de la
[etiqueta de un botón](07-buttons.md#el-contorno-y-la-sombra-de-la-etiqueta) forman parte, en cambio, de las
imágenes del botón: se recortan en sus bordes y comparten los colores de los botones
([Menus in depth](../../advanced-guide/04-menus-in-depth.md), en inglés).

## El menú emergente de un título

Un título puede tener un menú propio que se abre sobre la película: su **menú emergente**, una función
experimental.

![El menú emergente del título «Día 1» en el editor: una barra oscura con una fila para el sonido, otra para los subtítulos, otra para los capítulos y otra para los demás vídeos, sobre la pantalla gris que representa la película](../../images/es/popup-menu.webp)

Sus comandos están en el título, no en la lista de los menús:
[Vídeos y títulos](05-videos-and-titles.md#menú-emergente) dice cómo crearlo, abrirlo y quitarlo. Una vez
abierto en el editor, sus textos, imágenes, formas, botones, capas y guías son los de cualquier menú, y
**Ctrl+Z** también. Esto es lo que cambia:

* **La película está detrás.** El editor muestra en su lugar una pantalla gris oscuro, que nunca se graba. El
  menú no tiene ni fondo ni música: sus propiedades no los ofrecen. Deja libre la mayor parte de la imagen, y
  pon los textos y los botones sobre una forma, como la barra oscura del menú ya preparado: tienen que leerse
  sobre una escena clara igual que sobre una oscura. La barra y los nombres de las filas de ese menú están
  [bloqueados](#visible-y-bloqueado): desbloquéalos para moverlos.
* **No se le pone nombre.** BDStyler lo llama **Menú emergente de «Película»**, por su título, cuya
  línea es la que está seleccionada en el panel izquierdo mientras el menú está en el editor. No puede ser el
  menú principal, y ningún botón puede llevar a él: solo lo abre la tecla del mando.
* **Sus botones no pueden solaparse.** El formato de los discos lo prohíbe, y las comprobaciones rechazan el
  disco hasta que se separan. Deja **8 píxeles o más** entre dos botones, o nada en absoluto: donde casi se
  tocan, el disco no puede mostrar lo que hay dibujado entre ellos (la barra, por ejemplo), y las
  comprobaciones te avisan.
* **Reparte 254 colores** entre sus botones, sus textos, sus formas y sus imágenes, mientras que el fondo de
  un menú normal conserva todos los suyos. Los colores lisos y los textos no lo notan; una foto, un degradado
  o una sombra ancha pueden mostrar escalones.
* **Le caben unos cien botones**, todos en la pantalla a la vez. El menú ya preparado se queda dentro de lo
  que permite el formato; un menú tuyo que no lo haga se rechaza al empezar la compilación, con lo que hay
  que hacer.

## Los colores de todo el proyecto

**Paleta de colores…**, en la pestaña **Estilo** cuando no hay nada seleccionado (haz clic en una parte
vacía del menú), enumera cada color que usan los menús, cada uno con lo que pinta, y una vista previa de un
menú. Escribir «paleta» en la [búsqueda de comandos](04-the-window.md#la-barra-de-título) también la abre.

![La paleta de colores de una serie: las tres combinaciones de colores de su plantilla, cada color de los menús con lo que pinta, y el menú principal con esos colores](../../images/es/color-palette.webp)

* Haz clic en un color para cambiarlo: cambia **en todas partes** donde se usa, en cada menú, y cada
  elemento conserva su opacidad.
* En un proyecto hecho a partir de una plantilla también se ofrecen las **Combinaciones de colores** de
  la plantilla: un clic vuelve a pintar todos los menús con otra combinación. Un elemento que hayas
  pintado tú de otro color lo conserva. Un [menú emergente](#el-menú-emergente-de-un-título) sigue siendo
  oscuro: solo sus botones seleccionados siguen la combinación.
* El color de un contorno, de una sombra o del final de un degradado solo es uno de los colores de los
  menús mientras ese efecto está activo. Desactivado (un contorno de 0 píxeles, **Sombra** o **Degradado**
  sin marcar), no aparece en la lista, y ni un cambio de color ni una combinación de colores lo tocan.

Todo el cambio se deshace con un solo **Ctrl+Z**.

## Dar a tu proyecto los menús de una plantilla

Un proyecto ya hecho puede tomar los menús de una plantilla (de BDStyler o tuya) sin volver a empezar: sus
vídeos se quedan, con sus nombres, pistas, capítulos y ajustes.

1. Con el proyecto abierto, haz clic en **Archivo** y luego en **Nuevo**.
2. Elige una plantilla y una de sus combinaciones de colores, y haz clic en **Aplicar al proyecto abierto**
   (junto a **Crear el proyecto**).
3. Un cuadro muestra qué vídeo ocupa cada hueco de la plantilla, en el orden del proyecto; **Subir** y
   **Bajar** lo cambian. También dice lo que hace el cambio: qué menús se sustituyen, para qué vídeos no
   tiene hueco la plantilla y qué pasa con los menús de capítulos.
4. Haz clic en **Aplicar**. **Ctrl+Z** devuelve el proyecto anterior.

* **Todos los menús del disco se sustituyen** por los de la plantilla, con sus imágenes y textos. El nombre
  del proyecto y los ajustes del disco se quedan.
* El **título** escrito en el menú principal y su **música** se conservan, aunque la plantilla tenga los
  suyos, salvo que desmarques sus casillas. Un título demasiado largo para el de la plantilla se escribe con
  letra más pequeña, y el cuadro lo dice si aun así se cortara. Un título que muestra el nombre de un
  vídeo no se conserva.
* Lo que hace el **menú principal** [al final](#lo-que-sigue-a-un-menú), y al cabo de cuánto, también se
  conserva. Los finales de los demás menús desaparecen con ellos, y el cuadro dice cuáles.
* Un **hueco sin vídeo** se quita con sus botones, salvo que desmarques **Quitar los huecos sin vídeo**. Un
  **vídeo sin hueco** se queda en el disco, sin botón en los menús (salvo para un botón **Reproducir todo**,
  que también lo reproduce).
* Un [menú de capítulos generado por BDStyler](05-videos-and-titles.md#capítulos) se rehace con el estilo
  de la plantilla cuando esta tiene un menú de capítulos para ese vídeo; si no, se quita, y el cuadro lo
  dice: **Generar el menú de capítulos** lo vuelve a crear.
* Un **vídeo sin capítulos** recibe algunos, repartidos a lo largo de su duración, si los menús de la
  plantilla tienen botones de capítulo para él; el cuadro lo dice.
* Los [menús emergentes](05-videos-and-titles.md#menú-emergente) que hayas retocado se conservan (un botón
  que mostraba un menú desaparecido muestra el menú del mismo nombre, o si no el menú principal); los ya
  hechos se rehacen con los colores de los nuevos menús, con el contorno y la sombra que tenían sus botones.
  Un vídeo que no tenía recibe uno ya preparado si la plantilla los tiene (**Quitar el menú emergente** lo
  quita).

## Guardar tus menús como plantilla

**Archivo › Guardar como plantilla** guarda los menús del proyecto, con sus imágenes y su música, como una
plantilla tuya. Después se ofrece en las páginas **Inicio** y **Nuevo**, junto a las plantillas de
BDStyler. En la ventana que pide su nombre, una casilla de **Imágenes y música** deja un archivo **enlazado**
en lugar de solo copiarlo: cada proyecto nuevo lee entonces ese archivo tal como está (una miniatura rehecha
para cada disco, por ejemplo). Un [vídeo de fondo](#un-vídeo-de-fondo) no se conserva: el menú toma en su lugar
su color de fondo liso. Los menús emergentes de los títulos quedan fuera: sus botones son las pistas y
los capítulos de tus vídeos. Un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) pasa a ser
un hueco vacío, como cualquier vídeo. Para una plantilla con más títulos que los vídeos que tienes,
[añade huecos vacíos](05-videos-and-titles.md#añadir-un-hueco-vacío).
Consulta [Templates](../../advanced-guide/05-templates.md) (en inglés) para dar una plantilla a
otra persona.

Siguiente: [Los botones](07-buttons.md).
