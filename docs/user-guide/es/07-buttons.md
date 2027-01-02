# 7. Los botones

Un botón es lo que hace interactivo un menú: el espectador lo resalta con las flechas del mando a
distancia y lo valida con **OK**. Cada botón tiene un **aspecto** (en tres estados), una o varias
**acciones** y unos **vecinos** (el botón al que lleva cada flecha).

Añade uno con **Botón**, en la barra de herramientas (o **B**). Sus propiedades llenan el panel derecho: su
etiqueta y sus acciones en la pestaña **Propiedades**, su aspecto en la pestaña **Estilo** y las flechas en
la pestaña **Navegación**.

## La etiqueta y la fuente

* **Etiqueta** (pestaña **Propiedades**): el texto escrito en el botón, como «Reproducir» o «Capítulo 3».
* **Fuente**, **Tamaño**, **Negrita**, **Cursiva** (pestaña **Estilo**): como en un texto.

### El contorno y la sombra de la etiqueta

Las secciones **Contorno del texto** y **Sombra del texto** de la pestaña **Estilo**, debajo de la fuente, mantienen
legible una etiqueta sobre una foto o un vídeo detrás del menú. Se ajustan como las de un texto
([Los textos](06-menus.md#los-textos), [Las sombras](06-menus.md#las-sombras)) y valen para los tres estados. Las
letras conservan su tamaño, su sitio y sus líneas.

* Forman parte de las tres imágenes del botón: lo que saldría del botón (su caja, con la placa de un
  [texto separado de la imagen](#el-texto-separado-de-la-imagen)) se recorta. Deja sitio al botón alrededor de
  sus letras para un contorno ancho o una sombra lejana.
* Sus colores están entre los 254 que comparten los botones de un menú: una sombra suave añade tonos.
* Los botones nuevos, las plantillas y los menús emergentes ya hechos no tienen ninguno hasta que los activas;
  un menú de capítulos generado toma los del botón cuyo aspecto recibe. Un menú emergente que BDStyler vuelve a
  crear por sí solo conserva los tuyos; **Volver a crear el menú emergente** empieza sin ellos.
* La aplicación **Android** también los ajusta. **Sin probar en un reproductor de salón.**

## El aspecto, en tres estados

Un botón se dibuja tres veces, porque el espectador debe ver dónde está el resaltado:

* **Normal**: el botón cuando no está resaltado;
* **Seleccionado**: el botón resaltado por las flechas;
* **Activado**: el botón en el momento en que se pulsa **OK**, antes de que ocurra su acción.

La sección **Apariencia (3 estados)** de la pestaña **Estilo** tiene una pestaña por estado, con:

* **Fondo**: el color del interior del botón (totalmente transparente para un botón hecho solo de texto);
* **Borde** y **Grosor**: el marco que lo rodea;
* **Texto**: el color de la etiqueta.

**Radio de las esquinas** redondea las esquinas de un rectángulo o de un bocadillo, para los tres estados
(consulta [La forma de un botón](#la-forma-de-un-botón)). Para ver todos los botones del menú en un estado,
usa **Ver**, abajo en la ventana: **Estado normal**, **Estado seleccionado** o **Estado activado**.

Para dar a la vez la misma fuente y el mismo aspecto a varios botones, selecciónalos todos
([el estilo de varios elementos](06-menus.md#el-estilo-de-varios-elementos-a-la-vez)).

> [!TIP]
> Haz que el estado **Seleccionado** destaque claramente: otro color de fondo, o un borde grueso. En un
> televisor visto desde el sofá, un cambio sutil pasa desapercibido.

## La forma de un botón

**Forma** (desde la 2.3.0), arriba de la sección **Apariencia (3 estados)** de la pestaña **Estilo**, da a un
botón una de las quince [formas de las decoraciones](06-menus.md#las-formas): rectángulo (por defecto, como
antes), elipse, triángulo, rombo, estrella, corazón, flecha, bocadillo y las demás. Un botón tiene **una sola
forma para sus tres estados**: de un estado a otro cambian los colores, el borde y la imagen. Cada elección es
un paso para **Ctrl+Z**.

* El **fondo**, el **borde** y una [imagen](#imágenes-en-un-botón) siguen el contorno, y la imagen se
  recorta según él. Una [miniatura de vídeo](#las-miniaturas-de-vídeo) se coloca dentro de la forma, donde
  puede ser mucho más pequeña que en un rectángulo, sobre todo en una forma estrecha como un triángulo o una
  cruz: agranda el botón para verla.
* La **etiqueta** conserva el ancho que tiene en un rectángulo y se coloca donde la forma deja más sitio.
  En una forma que se estrecha, como un triángulo, un rombo o una estrella, una etiqueta larga sobresale del
  contorno, sobre el menú: agranda el botón o reduce las letras.
* **Radio de las esquinas** solo redondea las esquinas de un **rectángulo** y de un **bocadillo**; está
  atenuado para las demás formas.
* Para el disco, un botón sigue siendo su **caja** entera, el rectángulo que lo contiene: mantén separadas
  las cajas de dos botones, aunque sus formas no se toquen. Cuando su
  [texto está separado de la imagen](#el-texto-separado-de-la-imagen), esa caja abarca los dos.
* La aplicación **Android** muestra una forma elegida en el ordenador y la conserva, pero no permite elegir
  ninguna.

Las formas en los botones **todavía no se han probado en un reproductor**.

## Imágenes en un botón

En lugar de un color liso, un botón puede mostrar una imagen: una ilustración, una fotografía, un
icono. Se elige en la sección **Apariencia (3 estados)** de la pestaña **Estilo**, con los mismos tipos de
archivo que una imagen fija del menú (PNG, JPEG, BMP, GIF, WebP o TIFF). Un botón sin imagen muestra su
color liso, como antes.

* **Imagen de los tres estados** (encima de las pestañas de los estados): una imagen para el botón, en sus
  tres estados. **…** elige el archivo, **×** lo quita, y el campo también acepta una ruta escrita o
  pegada. Debajo, **Ajuste** dice cómo llena la imagen el botón: **Rellenar (recortar)** (el valor
  predeterminado) lo cubre y recorta lo que sobra, **Ajustar dentro** muestra la imagen entera y deja el
  fondo a su alrededor, y **Estirar** le da la forma del botón.
* **Imagen**, abajo en cada pestaña de los estados (**Normal**, **Seleccionado**, **Activado**): una imagen
  solo para ese estado, que ese estado muestra **en lugar de** la de los tres estados. Si se deja vacía,
  el estado muestra la imagen de los tres estados, o ninguna si no hay.

Cada elección, cambio o supresión es un paso de **Ctrl+Z**. La imagen se muestra enseguida en el editor,
en el estado elegido con **Ver** abajo en la ventana.

Cómo se dibuja, de atrás hacia delante: el color de **Fondo** del estado, la imagen, el **Borde**, y por
último la **etiqueta**. Por tanto:

* la imagen llena todo el botón, borde incluido, y se recorta según el contorno del botón (sus esquinas
  redondeadas, si es un rectángulo);
* el **Fondo** es la placa que hay detrás de la imagen: se ve donde la imagen es transparente, y a través
  de ella donde es translúcida. Para una imagen que deba mostrarse sola, haz el fondo totalmente
  transparente;
* la **etiqueta** se queda sobre la imagen. Déjala vacía para una ilustración que ya lleva su propio texto,
  o elige un color de **Texto** que se lea sobre la imagen;
* con una sola imagen para los tres estados, lo que distingue los estados es lo que se dibuja encima: un
  **Fondo** translúcido, un **Borde** grueso de un color claro en **Seleccionado**, el color del texto. O
  da al estado **Seleccionado** una imagen propia.

> [!WARNING]
> Una imagen que no está cuando se crea el disco (movida, eliminada) o que no se puede leer deja la caja
> simple en ese estado: el fondo, el borde y la etiqueta, sin ninguna imagen. La ventana **Compilar el
> disco** lo avisa, con el nombre del menú, del botón y del archivo, antes de codificar nada, y el disco se
> crea igualmente. En el editor, la caja simple se muestra enseguida.

> [!NOTE]
> Los botones de un menú comparten **254 colores** en total. Una imagen hecha de unos pocos colores planos
> los conserva; una fotografía se reduce a los colores que quedan, así que puede mostrar **bandas** donde
> se desvanece, y muchos botones con muchas fotografías hacen la reducción más gruesa para todos. Además,
> una imagen se reduce al tamaño del botón, de modo que una fotografía muy grande no pesa más en el disco
> que una pequeña. Las imágenes en los botones **todavía no se han probado en un reproductor**: haz antes
> un disco regrabable o una carpeta ([Crear el disco](09-making-the-disc.md)) y pruébalo en tu reproductor.

[Cómo se dibuja la imagen y se escribe en el disco](../../advanced-guide/04-menus-in-depth.md#the-picture-of-a-button) (en inglés).

## Lo que hace un botón: sus acciones

La sección **Acciones al validar** de la pestaña **Propiedades** enumera lo que ocurre cuando el espectador
pulsa **OK**. El botón **+** (**Añadir una acción**) añade una; para cada acción, elige su tipo:

| Acción | Hace | Ajustes |
|---|---|---|
| **Ninguna acción** | nada | |
| **Reproducir un título** | reproduce un título desde el principio | **Título** |
| **Reproducir títulos seguidos** | reproduce varios títulos, uno tras otro ([más abajo](#reproducir-títulos-seguidos)) | **Títulos que se reproducen seguidos** |
| **Ir a un menú** | muestra un menú | **Menú**; **(menú principal)** sigue al menú principal aunque lo cambies más tarde |
| **Reproducir desde un capítulo** | reproduce un título desde uno de sus capítulos | **Título**, **Capítulo** |
| **Reanudar la reproducción** (experimental) | vuelve al vídeo que se dejó, donde estaba ([más abajo](#el-botón-de-reanudar-experimental)) | ninguno |
| **Elegir la pista de audio** | cambia la pista de sonido | **Elegir por**: su número en el disco, o su [idioma](#elegir-por-el-idioma) |
| **Elegir los subtítulos** | muestra una pista de subtítulos, o ninguna | **Elegir por**: su número (o **Desactivados**), o su [idioma](#elegir-por-el-idioma) |

Un botón puede combinar acciones: **Elegir la pista de audio** 2, luego **Elegir los subtítulos** 1, luego
**Reproducir un título**: el espectador obtiene la película en el segundo idioma con los primeros
subtítulos. El orden de la lista no importa para los ajustes, pero:

* un botón hace **un solo salto**: solo se conserva el primer **Reproducir**, **Ir a** o **Reanudar la
  reproducción**, y las comprobaciones lo dicen si hay más;
* los números de las pistas son los de la columna **Disco** de la [pestaña
  Título](05-videos-and-titles.md#pistas-de-audio).

**Subir**, **Bajar** y **Eliminar la acción** reordenan y quitan acciones. BDStyler resume las acciones de
un botón en una frase, como «Elegir la pista de audio 2 y luego Reproducir el título «Película»».

### Reproducir títulos seguidos

Nuevo en la 2.11.0. Un solo botón puede reproducir varios títulos uno tras otro, sin volver al menú entre
ellos: los episodios de una velada, o los momentos de una boda.

1. Selecciona el botón. En **Acciones al validar**, haz clic en **+** y elige **Reproducir títulos seguidos**
   en **Acción**.
2. La lista **Títulos que se reproducen seguidos** muestra todos los títulos del proyecto, cada uno con una
   casilla que marcar. Una acción nueva los tiene todos marcados, en el orden del proyecto; los marcados se
   numeran en el orden en que se reproducirán.
3. Desmarca los títulos que no quieras. Para cambiar el orden, usa las flechas **Subir el título** y
   **Bajar el título**.

En el disco:

* el primer título de la serie empieza enseguida, y a cada título le sigue el siguiente;
* después del último, el disco hace lo que ese título dice en **Al final** (normalmente, volver al menú). El
  **Al final** de los títulos anteriores no se sigue durante la serie;
* un título iniciado con su propio botón sigue su propio **Al final**: elige ahí el menú si el «episodio 3»,
  solo, no debe continuar con el episodio 4;
* las elecciones de sonido y de subtítulos del mismo botón valen para todos los títulos de la serie;
* en el [menú emergente](05-videos-and-titles.md#menú-emergente), un botón que se queda en el título en
  reproducción (un capítulo, o su principio) mantiene la serie; un botón que inicia otro vídeo la termina.

Solo un botón puede iniciar una serie así (ni el final de un título ni el inicio del disco). Una serie tiene al
menos un título, y cada título una sola vez. **No se ha probado en un reproductor de salón.**

Las plantillas **Serie**, **Boda**, **Viaje** y **Bebé** lo usan: cada título vuelve al menú al terminar, y un
botón **Reproducir todo** (**Todo el viaje** en Viaje) los reproduce seguidos. Un proyecto creado a partir de
una de estas plantillas antes de la 2.11.0 mantiene sus títulos encadenados uno tras otro con **Al final**: para
cambiarlo, elige el menú en cada **Al final** y da al botón esta acción.

### El idioma elegido se recuerda

Cuando un botón elige una pista de audio o unos subtítulos, el disco lo recuerda: **cada título que se
inicie después** reproduce esa pista, si tiene una (de ese número, o en ese idioma). Un título que no la tiene
reproduce su primera pista de audio, y sus propios subtítulos **Al inicio**. Así funciona un menú
«Idiomas»: el espectador elige una vez, y todo el disco lo sigue.

> [!NOTE]
> Con **Número de pista**, el disco recuerda un **número**, no un idioma. Si la «pista 2» es el inglés en un
> título y un comentario en otro, el espectador obtendrá el comentario en ese. Da el mismo orden a las pistas de
> todos los títulos, o [elige por el idioma](#elegir-por-el-idioma).

### Elegir por el idioma

Nuevo en la 2.11.0. En un botón de un menú del disco, **Elegir la pista de audio** y **Elegir los subtítulos**
tienen un ajuste **Elegir por**:

* **Número de pista** (por defecto): la pista con ese número en la columna **Disco**, como más arriba;
* **Idioma**: la lista **Idioma** ofrece los idiomas de las pistas de audio, o de subtítulos, que tus títulos
  ponen en el disco, cada uno escrito en sí mismo («Français», «English», «Deutsch»; un idioma escrito con otro
  alfabeto se nombra en el idioma de la ventana). **Elegir por** aparece atenuado cuando ninguna pista tiene un
  idioma conocido.

Cada título reproduce entonces su **primera** pista en ese idioma, esté donde esté en la lista: cuando un título
tiene varias, como una banda sonora y un comentario, comprueba su orden. Un título sin ninguna pista en ese
idioma reproduce su primera pista de audio, o mantiene sus propios subtítulos **Al inicio**. Las comprobaciones
de la ventana **Compilar el disco** nombran esos títulos (salvo los pases de fotos y los títulos sin ningún
sonido o sin ningún subtítulo) y los que tienen varias pistas en el idioma; si la primera de varias pistas de
subtítulos es forzada y le sigue una completa, dicen que subas la completa por encima de ella, con las flechas
de la sección **Subtítulos** de la pestaña **Título**. La elección dura hasta que otro botón elige un número,
**Desactivados** u otro idioma. **No se ha probado en un reproductor de salón.**

### El botón de reanudar (experimental)

Nuevo en la 2.11.0, **experimental: nunca probado en un reproductor de salón**. **Reanudar la reproducción**
devuelve al espectador al vídeo que dejó para ir a los menús: ponlo en un botón del menú principal, por
ejemplo.

* Un vídeo queda «dejado» cuando el espectador pulsa **Top Menu** mientras se reproduce, o un botón de su menú
  emergente que lleva a un menú. Moverse por los menús, o volver a pulsar **Top Menu**, no cambia nada de eso.
* El botón retoma el vídeo donde estaba (un reproductor puede volver a empezar en una imagen cercana), con el
  sonido y los subtítulos que tenía. Si formaba parte de una serie de títulos seguidos, la serie continúa.
* Solo se recuerda el último vídeo dejado: iniciar otro lo sustituye. Sin ningún vídeo que reanudar (cuando el
  disco acaba de arrancar, o después de que el vídeo haya terminado), el botón no hace nada.
* Una pista de sonido o unos subtítulos que el espectador elija mientras tanto en los menús valen para los
  vídeos que se inicien después: el vídeo reanudado conserva los suyos.
* Solo los botones de los menús del disco tienen esta acción: no los de un menú emergente. No lo hagas el botón
  predeterminado del primer menú, ya que no hay nada que reanudar cuando arranca el disco.

### En el menú emergente de un título

Los botones de un [menú emergente](05-videos-and-titles.md#menú-emergente) tienen las mismas acciones, con
algunas diferencias:

* **Cada botón cierra el menú.** Un botón sin acción solo hace eso: donde los demás menús dicen **Ninguna
  acción**, aquí pone **Cerrar el menú**.
* **Elegir la pista de audio** y **Elegir los subtítulos** actúan enseguida sobre la película, que sigue. Las
  pistas son las del título, en una lista que da sus números y sus idiomas (aquí no se elige por el idioma).
  La elección se recuerda para los títulos que se inicien después, como más arriba. Si el título ya no tiene
  esa pista, el botón deja el sonido o los subtítulos como están, y las comprobaciones lo dicen.
* **Reproducir desde un capítulo** del mismo título va a él sin volver a iniciar la película. Los capítulos
  también están en una lista, con sus nombres y sus instantes. **Reproducir un título** del mismo título
  vuelve a su principio, también sin salir de la película (**Desde el principio** en el menú ya preparado).
* **Ir a un menú**, y **Reproducir un título** o **Reproducir desde un capítulo** cuando se trata de otro
  título, salen de la película, como hacen los botones de cualquier menú. **Reproducir títulos seguidos**
  empieza su serie por el primer título.
* **Reanudar la reproducción** no se ofrece: la película sigue reproduciéndose bajo el menú.
* **Sin imagen de un vídeo.** Una [miniatura de vídeo](#las-miniaturas-de-vídeo) se graba en el fondo de un
  menú, y un menú emergente no tiene fondo: sus botones no tienen la sección **Miniatura de vídeo**. Un botón
  que ya tiene una miniatura (copiado de otro menú, por ejemplo) muestra el símbolo de reproducción, también
  en el disco, y las comprobaciones lo dicen; elige **(ninguna: solo texto)** en **Título de origen** para
  quitarla. Una [imagen](#imágenes-en-un-botón) y una [forma](#la-forma-de-un-botón) funcionan como en
  cualquier botón.

## Pasar de un botón a otro: la navegación

En un reproductor, las flechas del mando van de un botón al siguiente. Para cada botón y cada flecha,
BDStyler guarda el botón al que lleva.

* **Calcular la navegación del menú**, en la pestaña **Navegación** de un botón (o del menú, sin nada
  seleccionado), las calcula todas a partir de la posición de los botones: ↓ va al botón más cercano por
  debajo, y así sucesivamente. Vuelve a ejecutarlo después de mover botones. En una cuadrícula de
  botones, como una página de capítulos, ← y → pasan también del final de una fila al principio de la
  siguiente, y del último botón al primero; ← desde el primer capítulo de una página lleva a
  **Anterior** y → desde el último, a **Siguiente**.
* Para cambiar una a mano, la pestaña **Navegación** de un botón tiene una lista por dirección (**Arriba**,
  **Abajo**, **Izquierda**, **Derecha**); **(ninguno)** significa que esa flecha no hace nada.
* **Seleccionado al abrir el menú** convierte este botón en el que está resaltado cuando aparece el menú
  (el **Botón predeterminado** del menú).

**Ver › Enlaces de navegación** dibuja flechas entre los botones, y **Ver › Números de los botones** los
numera, para comprobar los caminos de un vistazo. Un botón que se muestra demasiado pequeño para llevar su
número no lo tiene hasta que amplías la vista. La mejor comprobación es la
[simulación](08-trying-the-disc.md): ve a todas partes con las flechas.

Las comprobaciones de la ventana **Compilar el disco** te avisan de un botón al que no llega ninguna
flecha.

## Las miniaturas de vídeo

*Experimental, desde la 2.2.0: la imagen se graba en el menú y **ningún reproductor la ha mostrado todavía**.*

La sección **Miniatura de vídeo** de la pestaña **Propiedades** reserva la parte superior de un botón para
una imagen de un vídeo: elige un **Título de origen** y un **Momento**. El botón muestra entonces esa imagen
donde estaba el símbolo de reproducción, en cuanto BDStyler la ha tomado del vídeo (un momento, en segundo
plano; mientras tanto se muestra el símbolo), en el menú que editas y en las imágenes de los menús del
panel lateral. Un botón que no muestra ningún vídeo se dibuja como antes.

* **Dónde va.** La imagen ocupa el 62 % superior del interior del botón, y la etiqueta queda debajo (salvo que el
  [texto esté separado de la imagen](#el-texto-separado-de-la-imagen)). **Llena** su zona y lo que sobra se
  recorta, así que un botón ancho y bajo muestra una franja del vídeo: haz el botón más alto para ver más. Sigue
  el contorno del botón (sus esquinas redondeadas, si es un rectángulo).
* **La etiqueta** tiene lo que queda debajo de la imagen. Cuando una línea de sus letras es más alta que eso, se
  dibujan más pequeñas, tan grandes como ese espacio permite, para que una etiqueta de una línea no se corte:
  las letras de 40 píxeles de un botón nuevo, que mide 90 píxeles de alto, se dibujan a 22. El **Tamaño** del
  botón se queda como lo pusiste, y las letras se dibujan de nuevo a ese tamaño cuando el botón es lo bastante
  alto o no muestra vídeo. Cuando debajo de la imagen cabe menos de aproximadamente una línea y media de las
  letras, como en un botón nuevo, de una etiqueta demasiado larga para una línea solo se ve la primera: acórtala
  o ensancha el botón. Un botón de otra [forma](#la-forma-de-un-botón) tiene las letras de un rectángulo de su
  tamaño, y su imagen les hace sitio.
* **El momento** es el de una **imagen del vídeo**, como en un capítulo: 20 segundos en un vídeo de 23,976
  imágenes por segundo es la imagen que se muestra a los 20,020 s. Después del final del vídeo se toma la
  última imagen (las comprobaciones lo dicen).
* **En las tarjetas de las plantillas**, la imagen se elige cuando su título recibe su vídeo (a una
  décima parte de la duración, o un segundo después del inicio de su capítulo), y sigue a su capítulo si
  lo mueves, o toma la imagen de lo que reproduce la tarjeta cuando le das otro capítulo u otro vídeo, salvo
  que hayas elegido la imagen tú mismo.
* **Elegir en la imagen…**, bajo el momento, abre la imagen del título de origen. Muévete por ella como en
  los [capítulos](05-videos-and-titles.md#colocar-los-capítulos-en-la-imagen) (control deslizante, teclas,
  **‹** y **›**), o escribe un instante, y luego haz clic en **Elegir esta imagen**. La elección es un paso
  de **Ctrl+Z**. El botón está atenuado, con el motivo en su información emergente, hasta que el botón tiene
  un título de origen cuyo vídeo se ha analizado.
* **Cuándo se toma del vídeo.** Para el editor, en cuanto se muestra el menú o cambia el botón (cuando
  cambias el tamaño de un botón, BDStyler espera un momento después de que lo sueltes). Para el disco,
  cuando haces clic en **Compilar** ([Crear el disco](09-making-the-disc.md#compilar)), antes de dibujar los
  menús.
* **Cuando no hay imagen.** Un vídeo que falta, que todavía no se ha analizado o que ffmpeg no puede leer, o
  un botón demasiado pequeño para contener una imagen, conserva el **símbolo de reproducción**, en el editor
  y en el disco, y las comprobaciones y el registro dicen por qué. Un título que es un hueco vacío tampoco
  tiene imagen.
* **En el disco**, la imagen forma parte del **fondo** del menú, y la zona del botón se recorta de las tres
  imágenes del botón para que el fondo se vea a través: la imagen se **comprime** con el menú y sus
  **colores son ligeramente distintos**, más con un vídeo que no lleva etiquetas de color. Sobre un
  [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) del menú, es una imagen fija encima del vídeo en movimiento.
  La aplicación **Android** muestra el símbolo en su editor y toma las imágenes al compilar.
  [Los límites](../../advanced-guide/10-compatibility-and-limits.md) se enumeran en la guía avanzada (en inglés).

Sigue siendo posible usar una imagen propia: añádela como **Imagen** bajo el botón.

### El texto separado de la imagen

Desde la 2.8.0, el nombre de un botón que muestra un vídeo puede estar **separado de la imagen**, en una placa
propia, y la imagen ocupa entonces todo el botón. En la sección **Miniatura de vídeo** de la pestaña
**Propiedades**, marca **Texto separado de la imagen** (solo aparece en un botón que muestra un vídeo) y elige
dónde va la placa: **Debajo**, **A la derecha**, **A la izquierda** o **Encima**. La placa ocupa su sitio dentro
del botón cuando hay espacio suficiente; si no, va junto a la imagen, fuera de él.

* **Mover o redimensionar solo el texto.** Haz clic en el botón y luego en su placa: el marco y los tiradores
  rodean ahora el texto. Arrástralo, arrastra un tirador o usa las flechas del teclado. **Esc** vuelve al botón, y
  **Supr** no elimina el texto por sí solo. En **Zona del texto**, **X**, **Y**, **↔** y **↕** dan su posición y
  su tamaño. Mientras el texto no esté seleccionado, arrastrar la placa mueve el botón entero.
* **Varios botones.** Selecciónalos: en **Texto de los botones de vídeo**, las cuatro posiciones y **Dentro del
  botón** se aplican a todos ellos.
* **Volver a ponerlo dentro.** Desmarca la casilla (con varios botones, pulsa **Dentro del botón**): el botón
  recupera la caja que tenía antes de que colocaras el texto, siempre que desde entonces no hayas cambiado su
  tamaño, movido su texto ni vuelto a abrir el proyecto. Si no, ocupa la zona que cubren su imagen y su texto; si
  alejaste mucho el texto de la imagen, la imagen conserva su caja.
* **El aspecto.** La placa tiene el **Fondo**, el **Borde** y las esquinas redondeadas de cada uno de los tres
  estados, pero no su imagen ni la forma del botón; sus esquinas nunca se redondean más de 16 píxeles, o el texto se
  saldría de ellas. El texto va centrado, en varias líneas si hace falta; las letras se hacen más pequeñas para caber,
  hasta un tamaño pequeño, y a partir de ahí se cortan. Un botón con la etiqueta vacía no tiene placa.
* **En el disco**, la zona del botón cubre **a la vez** su imagen y su texto. BDStyler se niega a crear el disco
  si esa zona se solapa con otro botón: sepáralos.

**Generar el menú de capítulos…** puede crear sus botones así: con imágenes del vídeo en los botones, elige **Debajo**,
**A la derecha**, **A la izquierda** o **Encima** en su lista **Texto de los botones**
([capítulos](05-videos-and-titles.md#capítulos)).

## Los botones ocultos

Un botón cuya casilla **Visible** está desmarcada no se muestra ni se graba. Las flechas de los demás
botones que llevaban a él dejan entonces de hacer nada: vuelve a hacer clic en **Calcular la navegación del
menú**. Las comprobaciones enumeran cada botón oculto, por si alguno se ocultó por error.

Siguiente: [Probar el disco en la pantalla](08-trying-the-disc.md).
