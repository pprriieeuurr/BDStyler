# 6. Los menús

Un menú es una pantalla del disco: un fondo y, encima, textos, imágenes, formas y botones. Lo diseñas
como una diapositiva: hacer clic, arrastrar, escribir. Este capítulo lo cubre todo salvo los botones, que
tienen [su propio capítulo](07-buttons.md).

## Gestionar los menús

* **Inicio › Nuevo menú** añade un menú vacío.
* **Inicio › Renombrar** e **Inicio › Eliminar** actúan sobre el menú que muestra el editor (también en
  **Diseño › Menú**, y con un clic derecho sobre un menú en el panel izquierdo).
* **Inicio › Menú principal** convierte el menú mostrado en el **menú principal**: el que el disco
  muestra al iniciarse, el que vuelve a mostrar la tecla **Top Menu** del mando y al que lleva «volver al
  menú principal». El menú principal lleva una ★ en el panel izquierdo. Un disco siempre tiene uno: el
  primer menú, salvo que elijas otro.

Un disco puede tener todos los menús que quieras: uno para los capítulos, otro para los idiomas, otro para
los extras… Los botones llevan de uno a otro.

## Las propiedades de un menú

Haz clic en una parte vacía del menú (o pulsa **Esc**): el panel **Propiedades** muestra el propio menú.

* **Nombre**: el nombre del menú en BDStyler. El espectador no lo ve.
* **Resolución**: **1920 × 1080**, el tamaño de todo menú Blu-ray que graba BDStyler. Un proyecto hecho
  con una versión antigua de BDStyler puede tener menús de 1280 × 720: se abren, pero no se pueden
  grabar. Elige 1920 × 1080 para ellos y luego vuelve a colocar sus elementos.
* **Botón predeterminado**: el botón resaltado cuando aparece el menú; **(primer botón)** significa el
  primer botón del menú.
* **Fondo** y **Música**: ver más abajo.

## El fondo

**Diseño › Color de fondo** y **Diseño › Imagen de fondo**, o el grupo **Fondo** de las propiedades del
menú, donde **Tipo** ofrece:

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

Un menú puede reproducir música mientras se muestra. En el grupo **Música** de las propiedades del menú,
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

La pestaña **Insertar** (o el grupo **Insertar** de **Inicio**) añade:

| Elemento | Qué es | Atajo |
|---|---|---|
| **Texto** | una línea o un párrafo de texto | **T** |
| **Imagen** | un archivo de imagen: un logotipo, una foto, un dibujo con transparencia (PNG) | |
| **Forma** | una forma de color: Rectángulo, Elipse, Triángulo, Rombo, Pentágono, Hexágono, Octógono, Estrella, Corazón, Flecha, Galón, Paralelogramo, Cruz, Banderola, Bocadillo | |
| **Botón** | algo que el espectador puede validar: consulta [Los botones](07-buttons.md) | **B** |

El elemento nuevo aparece en el centro de la parte del menú que ves, seleccionado: sus propiedades están a
la derecha.

## Seleccionar, mover, cambiar el tamaño

* **Haz clic** en un elemento para seleccionarlo. **Ctrl**+clic añade un elemento a la selección, o lo
  quita. Arrastra sobre una parte vacía del menú para seleccionar todos los elementos de un rectángulo.
  **Ctrl+A** lo selecciona todo; **Esc** no selecciona nada.
* **Arrastra** un elemento seleccionado para moverlo. Las **flechas del teclado** lo mueven un píxel,
  **Mayús**+flechas diez.
* **Arrastra un tirador** (los cuadritos alrededor de la selección) para cambiar su tamaño.
* **Supr** elimina la selección.
* **Haz doble clic** en un elemento para ir a su campo principal en el panel **Propiedades** (el texto de
  un texto, la etiqueta de un botón).

### Posiciones exactas

El grupo **Geometría** de las propiedades da la posición (**X**, **Y**: la esquina superior izquierda, en
píxeles, desde la esquina superior izquierda del menú) y el tamaño (**Ancho**, **Alto**) del elemento.
Escribe los números para una composición exacta. El menú mide 1920 × 1080 píxeles.

### Visible y bloqueado

* **Visible**: desmárcalo para ocultar un elemento. Un elemento oculto no se muestra en el editor ni se
  graba. Útil para probar una variante sin borrar nada.
* **Bloqueado**: un elemento bloqueado no se puede mover ni redimensionar por error, por ejemplo una
  imagen de fondo.

## Organizar

### Alinear y distribuir

**Inicio › Alinear** abre la lista:

* **Alinear a la izquierda**, **Centrar horizontalmente**, **Alinear a la derecha**;
* **Alinear arriba**, **Centrar verticalmente**, **Alinear abajo**;
* **Distribuir horizontalmente**, **Distribuir verticalmente**: espacios iguales entre tres elementos o
  más; los dos elementos de los extremos no se mueven.

Las alineaciones se aplican a toda la selección. Un elemento solo se alinea con el menú: **Centrar
horizontalmente** lo pone en el centro de la pantalla.

### Apilar

Los elementos están unos encima de otros, el último añadido arriba. Para cambiarlo:

| Comando | Atajo |
|---|---|
| **Traer al frente** | **Ctrl+Mayús+]** |
| **Traer adelante** (un paso) | **Ctrl+]** |
| **Enviar atrás** (un paso) | **Ctrl+[** |
| **Enviar al fondo** | **Ctrl+Mayús+[** |

### Cuadrícula, magnetismo y zonas seguras

En la pestaña **Ver**:

* **Cuadrícula** (**Ctrl+'**) dibuja una cuadrícula sobre el menú, para alinear a ojo.
* **Magnetismo**: los elementos que se mueven o se redimensionan caen en pasos de diez píxeles.
* **Zonas seguras**: dos marcos. Algunos televisores cortan los bordes de la imagen: mantén los botones
  dentro del marco exterior (el 93 % de la pantalla, la zona de «acción») y los textos dentro del interior
  (el 90 %, la zona de «título»).

Nada de esto se graba: solo te ayudan en el editor.

## Copiar, pegar, duplicar

* **Ctrl+C**, **Ctrl+X** y **Ctrl+V** copian, cortan y pegan elementos, dentro de un menú, de un menú a
  otro, e incluso entre dos proyectos abiertos en dos ventanas de BDStyler.
* **Ctrl+D** duplica la selección, un poco desplazada.
* Todo se puede deshacer con **Ctrl+Z**, tantas veces como quieras, y rehacer con **Ctrl+Y**.

## Los textos

Las propiedades de un texto:

* **Contenido**: el texto en sí; **Intro** empieza una línea nueva.
* **Fuente**, **Tamaño**, **Negrita**, **Cursiva**.
* **Color**: haz clic en la muestra para elegir un color, con su opacidad.
* **Alineación**: **Izquierda**, **Centrado** o **Derecha**, dentro del marco del texto. El texto empieza
  en la parte superior de su marco.

Las fuentes son las de tu ordenador. El menú se dibuja como imágenes al crear el disco, así que el
reproductor no necesita ninguna fuente; pero un proyecto abierto en otro ordenador que no tiene la fuente
muestra otra.

## Las imágenes

* **Archivo**: la imagen, con **Examinar**. Las imágenes con transparencia (PNG) la conservan.
* **Ajuste**: **Rellenar (recortar)**, **Ajustar dentro** o **Estirar**, como en el fondo.

## Las formas

* **Forma**: una de las quince formas.
* **Relleno**: el color del interior, con su opacidad: un rectángulo oscuro semitransparente detrás de un
  texto lo hace legible sobre cualquier foto.
* **Contorno** y **Grosor**: el borde.
* **Radio de las esquinas**: esquinas redondeadas, para rectángulos y bocadillos.
* **Rotación**: 0, 90, 180 o 270 grados, para apuntar una flecha o un galón en otra dirección.

## Los colores de todo el proyecto

**Diseño › Paleta de colores** enumera cada color que usan los menús, cada uno con lo que pinta, y una
vista previa de un menú.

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
