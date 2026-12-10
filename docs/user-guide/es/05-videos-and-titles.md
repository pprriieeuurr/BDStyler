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
* **Detectar** busca en el propio vídeo fotogramas negros, silencios o cambios de escena y sustituye todos
  los capítulos por los que encuentra
  ([más abajo](#detectar-los-capítulos-por-la-imagen-y-el-sonido)).

Dos capítulos no pueden empezar en el mismo instante, ni después del final del vídeo: BDStyler se niega y
dice por qué. Haz que el primer capítulo empiece en `00:00:00.000`, al principio del vídeo, como esperan
los reproductores.

#### Colocar los capítulos en la imagen

Encima de la lista, el panel muestra **la imagen del vídeo** en un instante, para que puedas poner un
capítulo donde empieza una escena en lugar de adivinar su instante.

* Arrastra el control deslizante que hay bajo la imagen, o haz clic en él y usa las teclas: **←** y **→**
  avanzan o retroceden una imagen, **Mayús + ←** y **Mayús + →** un segundo, **Re Pág** y **Av Pág** diez
  segundos, **Ctrl + Re Pág** y **Ctrl + Av Pág** un minuto, **Inicio** y **Fin** van a la primera y a la
  última imagen. Los botones **−10 s** y **+10 s** a cada lado del control deslizante hacen lo mismo para
  diez segundos, y **−1 s**, **‹**, **›** y **+1 s** debajo de él para un segundo y una imagen.
* El instante entre los botones es el de la imagen mostrada, con la misma forma que la lista. Siempre es
  el instante de una imagen: a 23,976 imágenes por segundo, ninguna imagen empieza en `00:00:20.000`, así
  que al ir ahí se muestra la imagen de `00:00:20.020`. **Añadir**, con un instante escrito en el campo,
  añade exactamente el instante que has escrito.
* Una marca en el control deslizante muestra cada capítulo; el capítulo seleccionado tiene una más
  marcada.
* **Añadir aquí** añade un capítulo en el instante mostrado, y **Mover aquí** mueve allí el capítulo
  seleccionado. Cada uno es un paso de **Ctrl+Z**. Se aplican las negativas habituales: no se puede
  añadir un capítulo donde ya empieza otro.
* Seleccionar un capítulo de la lista muestra su imagen, y lo mismo hace hacer clic en el capítulo que ya
  está seleccionado, para volver a él después de mirar en otro sitio. También lo hace escribir un instante
  en el campo bajo la lista o cambiar un instante en la lista.

La imagen es la de **tu archivo de vídeo**. Al crear el disco, el codificador empieza un capítulo en una
imagen clave, la primera imagen en el instante del capítulo o después de él; un cambio de cadencia puede
desplazar esa imagen una posición. En un vídeo **copiado sin recodificar**, cada capítulo pasa a la imagen
clave más cercana del propio vídeo, que puede ser otra distinta de la que se muestra (dos capítulos que
caen en la misma imagen clave hacen que BDStyler codifique el vídeo en lugar de copiarlo); una nota bajo
la imagen lo dice.

Cuando no se puede mostrar ninguna imagen, un mensaje ocupa su lugar y dice por qué: el título es un hueco
de una plantilla que todavía espera su vídeo, el vídeo todavía no se ha analizado, no se encuentra el
archivo, o ffmpeg no ha podido leer una imagen. Los capítulos se pueden seguir escribiendo como antes.

> [!NOTE]
> Una plantilla cuyo menú tiene botones de capítulos necesita otros tantos capítulos. Cuando le das un
> vídeo sin capítulos, BDStyler reparte ese número de capítulos por igual a lo largo del vídeo. Nunca
> sustituye los capítulos reales de un vídeo.

#### Detectar los capítulos por la imagen y el sonido

**Detectar** busca los lugares donde termina una secuencia, en el propio vídeo, en lugar de cortarlo en
partes iguales: el fotograma negro de un fundido, el silencio entre dos programas, el corte de una
escena a otra. Sirve para una grabación de televisión, donde las pausas publicitarias son unos pocos
fotogramas negros y un momento de silencio, y para una película dividida en secuencias por fundidos. Está
bajo **Usar los del archivo**, con tres ajustes:

* **Método**
  * **Fotogramas negros**: un capítulo donde termina un fotograma negro. Los fundidos entre secuencias y,
    a menudo, las pausas de una grabación.
  * **Silencios**: un capítulo donde termina un silencio. Escucha la primera pista de sonido del título
    que va al disco (marcada en **Pistas de audio**), la que un reproductor reproduce por defecto.
  * **Negro y silencio**: un capítulo solo donde coinciden un fotograma negro y un silencio, en el momento
    en que termina el primero de los dos. Encuentra menos lugares, y los más probables de ser una pausa:
    una pausa en una grabación suele ser negra y silenciosa a la vez. Una que sea solo negra, o solo
    silenciosa, se escapa.
  * **Cambios de escena**: un capítulo en cada corte de la imagen. Una película tiene muchísimos, así que
    es el método más ruidoso: los capítulos son cortes arbitrarios, no secuencias, y la separación mínima
    hace la selección.
* **Separación mínima**: de 0,5 a 240 minutos, 2 minutos al principio. De varios lugares más cercanos
  entre sí que esa separación, BDStyler conserva el primero. El último capítulo tampoco es nunca más
  corto que la separación: un vídeo de 10 minutos con una separación de 2 minutos no recibe ningún
  capítulo después del minuto 8. Una detección nunca hace más de 999 capítulos: pasado ese número,
  BDStyler aumenta la separación.
* **Sensibilidad**: **Baja**, **Normal** o **Alta**. Cuanto más alta, más corto puede ser un fotograma
  negro o un silencio para contar, y menos oscuro o silencioso tiene que ser. **Normal** es el ajuste con
  el que se ha comprobado BDStyler.

Haz clic en **Detectar**. Una ventana muestra el avance mientras BDStyler lee todo el vídeo, y
**Cancelar** lo detiene: no cambia nada. Lleva tiempo. Para dos horas de vídeo 1080p, cuenta con unos 6 a
7 minutos, una extrapolación a partir de una medición sobre dos minutos de H.264 en cuatro núcleos de
procesador; un ordenador más lento, un vídeo 4K o HEVC tardan más. Una búsqueda solo de silencios solo
lee el sonido, y es mucho más rápida.

Cuando termina, la lista nueva **sustituye** a la antigua en un solo paso. El primer capítulo está en
`00:00:00.000`, y los capítulos se llaman «Capítulo 1», «Capítulo 2»… Un capítulo va donde **termina** el
fotograma negro o el silencio, ya que la secuencia empieza cuando se detiene. El mensaje bajo la tabla da
la cuenta, por ejemplo «3 capítulos detectados.» (el primero incluido). **Ctrl+Z** recupera la lista
anterior, con los nombres que habías escrito, que la lista nueva no conserva. Después trabaja con ella
como con cualquier lista: **Mover aquí** pone un capítulo en la imagen exacta, **Eliminar** quita uno, y
los nombres se pueden cambiar.

* Si un botón de un menú lleva a un capítulo que la lista nueva no tiene, el mensaje añade «hay botones que
  llevan al capítulo 12, el vídeo solo tiene 3». Entonces las comprobaciones detienen la compilación hasta
  que el título tenga suficientes capítulos o el botón lleve a otro sitio.
* Si no se encuentra nada, el mensaje dice «No se ha encontrado ningún corte: los capítulos no han
  cambiado. Prueba otro método, una sensibilidad mayor o una separación más corta.»
* **Detectar** necesita un vídeo analizado y que siga donde dice el proyecto. Si no, el botón está
  atenuado y su información emergente dice por qué (un hueco que todavía espera su vídeo, un vídeo sin
  analizar, un archivo sin vídeo); si el archivo ha desaparecido entretanto, el mensaje bajo la tabla lo
  dice al hacer clic.
* **Silencios** y **Negro y silencio** necesitan una pista de audio en el archivo.
* Un vídeo que **cambia a mitad**, en el tamaño de su imagen o en la disposición de su sonido (dos
  grabaciones unidas, una película en 5.1 y sus anuncios en estéreo), se lee hasta el final: lo que se
  encuentra antes y después del cambio se conserva, y un fotograma negro o un silencio que atraviesa el
  cambio cuenta una sola vez (igual que dos que están a menos de un segundo uno de otro). Se escapan dos
  cosas: un corte de la imagen justo en el instante en que cambia el tamaño, y un fotograma negro o un
  silencio que el cambio parte en dos trozos más cortos que la duración mínima de la sensibilidad
  ([guía avanzada](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle)).
* Ejecuta ffmpeg, así que ffmpeg debe estar instalado ([Instalar
  ffmpeg](02-installing.md#instalar-ffmpeg)). Una versión de ffmpeg a la que le falta el filtro de un
  método dice cuál en el mensaje («Este «ffmpeg» no puede hacer esta detección: le falta el filtro
  «scdet».»).
* Un fallo se muestra en rojo bajo la tabla. Cuando cita una ruta larga de un archivo, el mensaje se
  ajusta dentro del panel, y al señalarlo se ve el texto entero.

Los ajustes se comprobaron con vídeos de prueba hechos para ello, no con una colección de grabaciones
reales. Un fotograma negro o un silencio de una fracción de segundo se escapa en **Normal** y puede
necesitar **Alta**; una grabación con bandas negras alrededor de la imagen, o con ruido, puede necesitar
otro nivel. **Baja** y **Alta** son puntos de partida. La imagen sobre la lista muestra cada capítulo:
mírala antes de seguir. La [guía
avanzada](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound)
(en inglés) da los valores de cada nivel.

En un vídeo **copiado sin recodificar**, cada capítulo pasa a la imagen clave más cercana, como en los
capítulos escritos a mano. Los capítulos detectados están al menos a 30 segundos unos de otros (la
**Separación mínima** más pequeña) y un vídeo que se puede copiar tiene una imagen clave al menos cada
segundo, así que en la práctica no caen en la misma. Los capítulos que escribes tú, o que añades con
**Añadir aquí**, pueden estar más cerca que eso: si dos caen en la misma imagen clave, BDStyler codifica
el vídeo en lugar de copiarlo.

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
