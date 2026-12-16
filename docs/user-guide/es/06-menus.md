# 6. Los menús

Un menú es una pantalla del disco: un fondo y, encima, textos, imágenes, formas y botones. Lo diseñas
como una diapositiva: hacer clic, arrastrar, escribir. Este capítulo lo cubre todo salvo los botones, que
tienen [su propio capítulo](07-buttons.md).

## Gestionar los menús

* **Nuevo menú**, en la barra de herramientas (o el botón **+** y la tarjeta **Nuevo menú** de los menús,
  en el panel izquierdo), añade un menú vacío.
* Haz clic derecho en un menú del panel izquierdo para **Abrir**, **Renombrar…** o **Eliminar** ese menú
  (**F2** y **Supr** renombran y eliminan el menú seleccionado).
* **Establecer como menú principal**, en ese mismo menú del clic derecho, lo convierte en el **menú
  principal**: el que el disco muestra al iniciarse, el que vuelve a mostrar la tecla **Top Menu** del mando
  y al que lleva «volver al menú principal». El menú principal lleva una ★ en el panel izquierdo. Un disco
  siempre tiene uno: el primer menú, salvo que elijas otro.

Un disco puede tener todos los menús que quieras: uno para los capítulos, otro para los idiomas, otro para
los extras… Los botones llevan de uno a otro.

## Las propiedades de un menú

Haz clic en una parte vacía del menú (o pulsa **Esc**): la pestaña **Propiedades** del panel derecho
muestra el propio menú, en secciones: **Menú**, **Fondo**, **Música** e **Información**.

* **Nombre**: el nombre del menú en BDStyler. El espectador no lo ve.
* **Resolución**: el tamaño del menú, que es **el tamaño del disco**: 1920 × 1080 en un disco normal,
  1280 × 720 en un **disco 720p** (un formato experimental, probado solo en parte en un único reproductor, a 50 imágenes por segundo únicamente: consulta
  [Crear el disco](09-making-the-disc.md)). Se muestra, no se elige. Un menú de otro tamaño (un proyecto
  hecho para otro disco, o con una versión antigua de BDStyler) lo dice en rojo bajo el tamaño, y no se
  puede grabar hasta que se convierta: pulsa **Convertir al formato del disco**. El menú toma el tamaño
  del disco, y sus elementos, sus textos, sus bordes y tus guías se mueven y se redimensionan en la misma
  proporción, en un solo paso para **Ctrl+Z**. Un menú de 1280 × 720 convertido a 1920 × 1080 y de vuelta
  puede acabar con un píxel de diferencia aquí y allá; **Ctrl+Z** es la vuelta exacta. Cambiar el formato
  de vídeo del disco convierte todos sus menús a la vez.
* **Botón predeterminado**: el botón resaltado cuando aparece el menú; **(primer botón)** significa el
  primer botón del menú.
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
* **Vídeo en bucle**: se ofrece, pero **todavía no se graba**: el disco usa en su lugar el color de fondo,
  y las comprobaciones lo dicen.

Mejor resultado: una imagen de 1920 × 1080 píxeles, o más grande, con la forma 16:9.

## La música

Un menú puede reproducir música mientras se muestra. En la sección **Música** de las propiedades del menú,
**Elegir…** toma un archivo de sonido (MP3, M4A, AAC, FLAC, OGG, Opus, WAV, WMA, AC-3, MKA); **Quitar**
lo retira; un menú sin música es silencioso.

La música suena en bucle mientras se muestra el menú. Una música corta se repite seguida hasta durar al
menos cinco minutos.

> [!WARNING]
> **La música de los menús es experimental.** En el único reproductor que la ha reproducido, cada vez que
> la música volvía a empezar la pantalla se ponía negra unos segundos y el resaltado volvía al primer
> botón. La versión 1.0 cambia la forma en que el disco lo gestiona, pero desde entonces no la ha
> reproducido ningún reproductor. Pruébala primero en un disco regrabable.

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

* **Haz clic** en un elemento para seleccionarlo. **Ctrl**+clic añade un elemento a la selección, o lo
  quita. Arrastra sobre una parte vacía del menú para seleccionar todos los elementos de un rectángulo.
  **Ctrl+A** lo selecciona todo; **Esc** no selecciona nada.
* **Arrastra** un elemento seleccionado para moverlo. Las **flechas del teclado** lo mueven un píxel,
  **Mayús**+flechas diez.
* **Arrastra un tirador** (los cuadritos alrededor de la selección) para cambiar su tamaño.
* **Supr** elimina la selección.
* **Haz doble clic** en un elemento para ir a su campo principal en la pestaña **Propiedades** (el texto de
  un texto, la etiqueta de un botón). En un elemento de un [grupo](#agrupar), también lo saca de su grupo.

### Posiciones exactas

La sección **Posición** de la pestaña **Propiedades** da la posición (**X**, **Y**: la esquina superior
izquierda, en píxeles, desde la esquina superior izquierda del menú) y el tamaño (**↔** ancho, **↕** alto)
del elemento. Escribe los números para una composición exacta. El menú mide 1920 × 1080 píxeles (1280 × 720
en un disco 720p: el tamaño del menú es el del disco). La sección de encima, que lleva el nombre de la clase
de elemento (**Texto**, **Imagen**, **Forma** o **Botón**), contiene su **Nombre**, que es solo para ti.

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

* un clic en uno de ellos, o un marco dibujado sobre uno de ellos, selecciona todo el grupo; **Ctrl**+clic
  en uno de ellos añade todo el grupo a la selección, o lo quita de ella;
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
dentro del marco, y cada elemento se mueve la misma distancia. Los elementos conservan su disposición
entre sí, aunque no estén en la cuadrícula. Un elemento **bloqueado** de la selección se queda donde está
y no forma parte de la caja.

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
  agrupar, desagrupar y el lugar en la pila.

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

* **Contenido**: el texto en sí; **Intro** empieza una línea nueva.
* **Fuente**, **Tamaño**, **Negrita**, **Cursiva**.
* **Color**: haz clic en la muestra para elegir un color, con su opacidad.
* **Alineación**: **Izquierda**, **Centrado** o **Derecha**, dentro del marco del texto. El texto empieza
  en la parte superior de su marco.

Las fuentes son las de tu ordenador. El menú se dibuja como imágenes al crear el disco, así que el
reproductor no necesita ninguna fuente; pero un proyecto abierto en otro ordenador que no tiene la fuente
muestra otra.

## Las imágenes

Los dos están en la pestaña **Propiedades**:

* **Archivo**: la imagen, con el botón **…** para buscarla. Las imágenes con transparencia (PNG) la
  conservan.
* **Ajuste**: **Rellenar (recortar)**, **Ajustar dentro** o **Estirar**, como en el fondo.

## Las formas

**Tipo** y **Rotación** están en la pestaña **Propiedades**, y el resto en la pestaña **Estilo**:

* **Tipo**: una de las quince formas.
* **Relleno**: el color del interior, con su opacidad: un rectángulo oscuro semitransparente detrás de un
  texto lo hace legible sobre cualquier foto.
* **Contorno** y **Grosor**: el borde.
* **Radio de las esquinas**: esquinas redondeadas, para rectángulos y bocadillos.
* **Rotación**: 0, 90, 180 o 270 grados, para apuntar una flecha o un galón en otra dirección.

## Los colores de todo el proyecto

**Paleta de colores…**, en la pestaña **Estilo** cuando no hay nada seleccionado (haz clic en una parte
vacía del menú), enumera cada color que usan los menús, cada uno con lo que pinta, y una vista previa de un
menú. Escribir «paleta» en la [búsqueda de comandos](04-the-window.md#la-barra-de-título) también la abre.

![La paleta de colores de una serie: las tres combinaciones de colores de su plantilla, cada color de los menús con lo que pinta, y el menú principal con esos colores](../../images/color-palette.png)

* Haz clic en un color para cambiarlo: cambia **en todas partes** donde se usa, en cada menú, y cada
  elemento conserva su opacidad.
* En un proyecto hecho a partir de una plantilla también se ofrecen las **Combinaciones de colores** de
  la plantilla: un clic vuelve a pintar todos los menús con otra combinación. Un elemento que hayas
  pintado tú de otro color lo conserva.

Todo el cambio se deshace con un solo **Ctrl+Z**.

## Guardar tus menús como plantilla

**Archivo › Guardar como plantilla** guarda los menús del proyecto, con sus imágenes y su música, como una
plantilla tuya. Después se ofrece en las páginas **Inicio** y **Nuevo**, junto a las plantillas de
BDStyler. Consulta [Templates](../../advanced-guide/05-templates.md) (en inglés) para dar una plantilla a
otra persona.

Siguiente: [Los botones](07-buttons.md).
