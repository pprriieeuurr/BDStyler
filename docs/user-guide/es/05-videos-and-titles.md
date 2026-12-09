# 5. Vídeos y títulos

Cada vídeo del disco es un **título**. Este capítulo muestra cómo añadirlos y cómo ajustar lo que el
espectador encontrará en cada uno: capítulos, pistas de sonido y subtítulos.

## Añadir vídeos

* **Inicio › Añadir vídeos** (también en las pestañas **Insertar** y **Títulos**) y luego elige uno o
  varios archivos.
* O arrastra los archivos desde tu gestor de archivos y suéltalos en la ventana.

BDStyler acepta los archivos de vídeo habituales: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv`, y cualquier otro archivo que ffmpeg lea (elige **Todos los archivos** en la ventana para
abrir).

Si el proyecto viene de una plantilla, los vídeos llenan primero sus **huecos** (los títulos que esperan
un vídeo), en el orden natural de sus nombres de archivo: `Episodio 2` va antes que `Episodio 10`. Pon
nombre a tus archivos en el orden que quieras, o llena los huecos uno a uno. Los vídeos que sobren se
convierten en títulos nuevos, al final de la lista.

### Asignar o sustituir un vídeo

* Haz doble clic en un hueco del panel izquierdo, o selecciona un título y haz clic en **Títulos › Elegir
  el vídeo**.
* En un título que ya tiene vídeo, el mismo comando lo sustituye. El título conserva su nombre, lo que
  viene después y los botones que llevan a él.

### Quitar lo que no necesitas

* **Títulos › Quitar los huecos vacíos** quita cada título que todavía no tiene vídeo, y los botones que
  llevaban a él. Lo que venía después se vuelve a enlazar: en una serie de seis episodios de los que has
  llenado cuatro, el episodio 4 vuelve entonces al menú en lugar de pasar a un episodio 5 vacío.
* **Títulos › Eliminar** elimina el título seleccionado. Los botones que llevaban a él se quedan sin
  destino: su acción se lee **Reproducir un título (no encontrado)** en el panel **Propiedades**, y en el
  disco no harían nada. Dales otra acción, o elimínalos también.

## El análisis de un vídeo

Cuando se añade un vídeo, BDStyler lo lee con ffprobe: su duración, su imagen, sus pistas de sonido, sus
subtítulos y sus capítulos. Entonces el título muestra uno de estos símbolos en el panel izquierdo:

* **○ vídeo por elegir**: un hueco de una plantilla, todavía sin vídeo.
* **✓ conforme**: la imagen y el sonido ya siguen las reglas del Blu-ray.
* **↻ por convertir**: el vídeo se convertirá al crear el disco. Es lo normal en casi todos los vídeos:
  los teléfonos, las cámaras e internet usan otros formatos distintos del Blu-ray.
* **✗ ninguna pista de vídeo**: el archivo no contiene imagen, por ejemplo un archivo de sonido.
* **? sin analizar**: ffprobe no ha podido leer el archivo, o no se encuentra ffmpeg. El título se añade
  igualmente, y la barra de estado dice qué ha fallado.

Pasa el ratón por encima del título para leer el detalle, o usa **Títulos › Informe de análisis** para el
informe completo de cada pista. **Títulos › Volver a analizar** vuelve a leer el archivo, después de
sustituirlo o de reparar ffmpeg.

## El panel Título

Selecciona un título en el panel izquierdo: el panel derecho muestra todo lo que le afecta. Cada cambio se
deshace con **Ctrl+Z**.

![El panel Título: el nombre, el archivo y su análisis, lo que ocurre al final, los capítulos y las pistas de audio y de subtítulos](../../images/title-panel.png)

### Nombre, archivo y análisis

* **Nombre**: el nombre del título en BDStyler (en el panel izquierdo, en las acciones de los botones). El
  espectador nunca lo ve: lo que aparece en la pantalla es el texto de los botones.
* **Archivo**: el vídeo, con **Elegir el vídeo…** (o **Sustituir el vídeo…**).
* **Análisis**: el resultado del análisis, con **Volver a analizar** e **Informe…**.

### Reproducir

* **Al final**: lo que hace el reproductor cuando termina el título:
  * **Volver al menú principal** (la opción habitual);
  * **Menú «…»**: otro menú, como el de capítulos o el de extras;
  * **Reproducir «…»**: otro título, para encadenar episodios o los momentos de una boda;
  * **Detener la reproducción**.
* **Vídeo**: cómo se trata la imagen.
  * **Automático (convertir si es necesario)**: el vídeo se convierte al formato Blu-ray. Deja esta
    opción.
  * **Recodificar siempre**: hoy es igual que **Automático**: la imagen siempre se convierte.
  * **Copiar sin recodificar (experimental)**: un vídeo que ya está en formato Blu-ray (H.264,
    1920 × 1080, 23,976 imágenes por segundo) se copia tal cual, sin ninguna pérdida y mucho más rápido.
    BDStyler lo comprueba imagen por imagen; si no sirve, se convierte igualmente, con un aviso. Por
    ahora, solo un reproductor de salón ha reproducido un vídeo copiado: prueba un disco así en el tuyo.

### Capítulos

La lista de capítulos, cada uno con su instante de inicio y un nombre opcional. Los instantes se escriben
`horas:minutos:segundos.milisegundos`, como `00:05:30.000` para cinco minutos y medio.

* Haz clic en un instante o en un nombre para cambiarlo.
* Escribe un instante en el campo bajo la lista y haz clic en **Añadir**; con el campo vacío, **Añadir**
  coloca un capítulo después del último.
* **Eliminar** elimina el capítulo seleccionado.
* **Crear capítulos** sustituye todos los capítulos por uno cada N minutos (elige N en **Cada**).
* **Usar los del archivo** recupera los capítulos que contiene el archivo de vídeo, si los tiene.

Dos capítulos no pueden empezar en el mismo instante, ni después del final del vídeo: BDStyler se niega y
dice por qué. Haz que el primer capítulo empiece en `00:00:00.000`, al principio del vídeo, como esperan
los reproductores.

> [!NOTE]
> Una plantilla cuyo menú tiene botones de capítulos necesita otros tantos capítulos. Cuando le das un
> vídeo sin capítulos, BDStyler reparte ese número de capítulos por igual a lo largo del vídeo. Nunca
> sustituye los capítulos reales de un vídeo.

### Pistas de audio

Un vídeo puede llevar varias pistas de sonido: idiomas, un comentario, una audiodescripción. La tabla las
enumera todas:

* **Grabada**: desmarca una pista para dejarla fuera del disco. Siempre queda al menos una.
* **Pista** e **Idioma**: el idioma es un código de tres letras: `spa` (español), `eng` (inglés), `fre`
  (francés), `ger` (alemán), `ita` (italiano), `und` (indeterminado)… Los reproductores lo muestran en su
  menú de audio. Corrígelo si el archivo dice `und`.
* **En el disco**: el número que tendrá la pista en el disco y en qué se convierte: **copiada** tal cual
  (una pista Dolby Digital que sigue las reglas), o **codificada** en Dolby Digital (AC-3), en 5.1 o en
  estéreo.
* Las flechas suben o bajan una pista: la primera pista es la que el reproductor reproduce por defecto, y
  los números son los que usan los botones «Elegir la pista de audio 2».

Un vídeo sin sonido recibe una pista silenciosa: todo título Blu-ray debe tener una.

### Subtítulos

La tabla enumera los subtítulos que contiene el vídeo y los archivos de subtítulos que añades.

* **Añadir SRT…** añade un archivo de subtítulos en formato SRT, el más común. Su idioma se adivina por
  su nombre: `pelicula.es.srt` está en español, `pelicula.en.srt` en inglés. Compruébalo en la columna
  **Idioma**.
* **Quitar** quita el archivo SRT seleccionado (las pistas propias del vídeo se desmarcan en su lugar).
* **Grabada**, **Idioma**, **En el disco** y las flechas funcionan como en las pistas de audio. Un disco
  contiene como máximo 32 pistas de subtítulos por título.
* **Al inicio**: una pista que se muestra desde el principio del título, por ejemplo los subtítulos en
  español de una película en inglés. Sin ella, el título empieza sin subtítulos, y el espectador los
  activa con el mando o con un botón de menú.

BDStyler dibuja el texto de los subtítulos como imágenes, la forma que necesitan los reproductores
Blu-ray. Su tamaño (pequeños, normales o grandes) y su color (blancos o amarillos) se eligen para todo el
disco en la ventana **Compilar el disco**. La cursiva y la negrita se conservan, y una línea puede ir en
la parte de arriba de la imagen.

Algunos subtítulos todavía no pueden ir al disco: los subtítulos en imágenes de los DVD o de las
grabaciones de televisión, y los subtítulos Blu-ray hechos para otro tamaño de imagen. La tabla los marca
como **No grabada**.

## Conviene saber

* **Tamaño de la imagen**: cada título está en Full HD, 1920 × 1080. Un vídeo más pequeño se amplía, uno
  más grande (4K) se reduce, y un vídeo que no tiene la forma 16:9 recibe bandas negras, sin deformarse.
* **Fotogramas por segundo**: un disco de BDStyler se reproduce a 23,976 imágenes por segundo, la
  cadencia del cine. Los vídeos grabados a 25, 30, 50 o 60 imágenes por segundo (la mayoría de los
  teléfonos y cámaras) se convierten: se repiten o se saltan imágenes, lo que puede hacer que algunos
  movimientos se vean un poco entrecortados. Las comprobaciones de la ventana **Compilar el disco** lo
  indican para cada título. La
  [guía avanzada](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) (en inglés)
  explica cómo hacer un disco a 25 o 29,97 imágenes por segundo.
* **Vídeos entrelazados** (videocámaras antiguas, grabaciones de televisión): se convierten sin quitar el
  entrelazado: pueden aparecer finas rayas horizontales en los movimientos. Desentrelázalos primero en un
  programa de edición.
* **Calidad**: la conversión conserva lo mejor posible la calidad del vídeo; no puede añadirla.

Siguiente: [Los menús](06-menus.md).
