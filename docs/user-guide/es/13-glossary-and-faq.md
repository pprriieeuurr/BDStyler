# 13. Glosario y preguntas

## Glosario

* **16:9**: la forma de una imagen panorámica, 16 unidades de ancho por 9 de alto. Los menús y los vídeos
  Blu-ray son 16:9 (1920 × 1080 píxeles).
* **720p**: una imagen de 1280 × 720 píxeles, mostrada entera (no en medias imágenes). BDStyler puede crear
  un disco en ese formato, como experimento: un disco 720p se **ha probado solo en parte en un
  único reproductor**, a 50 imágenes por segundo únicamente. Consulta [Crear el disco](09-making-the-disc.md#codificación).
* **AC-3** (Dolby Digital): el formato de sonido que BDStyler da a las pistas de sonido que convierte, que
  leen todos los reproductores Blu-ray, en estéreo o en 5.1.
* **Acción**: lo que hace un botón cuando el espectador lo valida: reproducir un título, mostrar un menú,
  elegir una pista de sonido…
* **Activado**: el aspecto de un botón en el momento en que se pulsa **OK**.
* **Análisis**: lo que BDStyler averigua de un vídeo cuando se añade: duración, imagen, sonido,
  subtítulos, capítulos. Se indica con un punto de color en el panel izquierdo, y con ✓, ↻, ⚠, ✗, ? u ○ en
  la pestaña **Título**.
* **ASS, SSA** (SubStation Alpha): un formato de archivo de subtítulos con estilos, colores y posiciones;
  BDStyler conserva el texto, la cursiva, la negrita, el subrayado y el lugar de una línea (arriba, en medio
  o abajo).
* **AVCHD**: un formato de discos de alta definición que cabe en un DVD, con las imágenes y los menús de un
  disco Blu-ray. BDStyler lo crea cuando el disco es un DVD-5 o un DVD-9 (desde la 2.6.0, experimental).
  Necesita un reproductor Blu-ray que lea discos AVCHD; un reproductor de DVD no puede reproducirlo. Consulta
  [Discos AVCHD en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental).
* **BD-25**, **BD-50**: Blu-ray vírgenes de 25 GB (una capa) y de 50 GB (dos capas).
* **BD-R**: un Blu-ray que se escribe una vez. **BD-RE**: uno que se puede borrar y volver a escribir.
* **BDMV**: la carpeta que contiene un disco Blu-ray (o un disco AVCHD): sus vídeos, sus menús y sus listas
  de reproducción.
* **Botón**: un elemento de un menú que el espectador puede resaltar y validar.
* **Botón predeterminado**: el botón resaltado cuando aparece un menú.
* **Capítulo**: un punto de un título al que el espectador puede saltar.
* **Carpeta del disco**: la carpeta donde la compilación escribe el disco (`BDMV` y `CERTIFICATE`).
* **Combinación de colores**: uno de los tres juegos de colores de una plantilla.
* **Compilar**: crear el disco en el disco duro: convertir los vídeos, dibujar los menús y los
  subtítulos, escribir la carpeta del disco y la imagen ISO.
* **Comprobar un disco**: leer un disco que se grabó antes y compararlo con su imagen, sin escribir nada
  (consulta [Comprobar un disco](10-burning.md#comprobar-un-disco)).
* **Conservar estilos**: para una pista de subtítulos ASS o SSA (experimental), dibujarla con los colores y
  en los lugares que dice su guion en lugar del aspecto del disco. El contorno sigue siendo negro, las
  letras son opacas, y el texto nunca se acerca a un borde más que los márgenes del disco. Consulta [Vídeos y
  títulos](05-videos-and-titles.md#subtítulos).
* **Copias**: el número de discos que se graban seguidos a partir de una misma imagen, en la ventana
  **Grabar el disco** (consulta [Grabar varias copias](10-burning.md#grabar-varias-copias)).
* **CRF**: el ajuste de la calidad del vídeo: 19 para **Calidad estándar**, 17 para **Alta calidad**.
  Cuanto más bajo, más fino y más grande.
* **Desfase (de una pista de subtítulos)**: un desplazamiento en el tiempo de toda la pista, en milisegundos,
  desde la 1.5.0: un número positivo muestra los subtítulos más tarde, uno negativo antes. Vale para todo tipo
  de pista de subtítulos. Lo que empuja fuera del vídeo no se graba, y el registro dice cuántos. Todavía no
  probado en un reproductor. Consulta [Vídeos y títulos](05-videos-and-titles.md#subtítulos).
* **Diagnóstico**: la comprobación de un disco terminado, con comprobaciones que no dependen de cómo se
  escribió.
* **DTS**: un formato de sonido de los cines y de los discos Blu-ray, que se encuentra a menudo en 5.1 en
  los archivos de vídeo. BDStyler lo convierte a AC-3 salvo que le pidas copiarlo ([Vídeos y
  títulos](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original), experimental).
  **DTS-HD High Resolution** y **DTS-HD Master Audio** son formas más ricas de él, la segunda sin pérdida.
* **Duración del menú**: cuánto dura el clip de un menú con música o con un vídeo antes de que el reproductor lo
  vuelva a empezar (desde la 2.8.0). Consulta [La duración de un menú](06-menus.md#la-duración-de-un-menú).
* **DVD-5**, **DVD-9**: las dos capacidades de DVD para las que BDStyler crea discos AVCHD, 4,7 GB (una
  capa) y 8,5 GB (dos capas). Los DVD grabables se escriben una vez (**DVD+R**, **DVD-R**, **DVD+R DL**) o se
  pueden borrar y volver a escribir (**DVD+RW**, **DVD-RW**).
* **DVDStyler**: otro programa libre, que crea DVD. BDStyler puede empezar un disco a partir de uno de sus
  proyectos, un archivo `.dvds` (experimental): consulta [Importar un proyecto de
  DVDStyler](04-the-window.md#importar-un-proyecto-de-dvdstyler-experimental).
* **Entrelazado**: una forma antigua de grabar, por medias imágenes, que usaban las videocámaras antiguas
  y la televisión. Los bordes en movimiento muestran finas rayas (un «peine») cuando las medias imágenes
  se muestran como imágenes completas. BDStyler **desentrelaza** un vídeo así cuando lo convierte:
  consulta [Vídeos y títulos](05-videos-and-titles.md#reproducción). Una opción experimental escribe en
  cambio 1080i real, hecho de medias imágenes (conservadas del vídeo, o construidas a partir de un vídeo
  progresivo al doble de la velocidad del disco; probado solo en parte en un único reproductor para las conservadas, todavía no probado en un reproductor para las construidas).
* **ffmpeg**, **ffprobe**: los programas libres que BDStyler usa para leer y convertir los vídeos.
* **Formato de vídeo**: el tamaño de las imágenes del disco, de sus películas y de sus menús: 1080 (Full
  HD, el predeterminado) o 720p (experimental). Se elige en la ventana **Compilar el disco** y se guarda
  en el proyecto.
* **Fotogramas por segundo**: el número de imágenes por segundo de un vídeo. Un disco de BDStyler tiene
  una sola velocidad de imagen, 23,976 salvo que elijas 25 o 29,97 en la ventana **Compilar el disco**;
  un vídeo a otra velocidad se convierte, salvo la copia forzada de un 1080p a 50 o 59,94 en un Blu-ray, fuera de la norma
  ([Vídeos y títulos](05-videos-and-titles.md#reproducción)). Consulta [Crear el disco](09-making-the-disc.md#codificación).
* **Full HD**: una imagen de 1920 × 1080 píxeles.
* **Grabar**: escribir una imagen ISO en un disco virgen. **Grabadora**: la unidad que lo hace.
* **Guía**: una línea que cruza un menú, que arrastras fuera de una regla para alinear elementos: se
  pegan a ella. Es solo una ayuda del editor y no se graba. Consulta [Reglas y
  guías](06-menus.md#reglas-y-guías).
* **H.264**: el formato de vídeo de los discos que crea BDStyler, convertido por x264.
* **Hueco**: un título de una plantilla que espera su vídeo.
* **Imagen ISO**: un solo archivo que contiene todo un disco, listo para grabar.
* **libbluray**: una biblioteca libre que lee discos Blu-ray, usada por VLC y por el diagnóstico de
  BDStyler.
* **LPCM**: el sonido sin comprimir del Blu-ray. BDStyler puede escribir un sonido sin pérdida como LPCM
  cuando conservas el sonido original de una pista (experimental). Una pista LPCM 5.1 a 48 kHz y 24 bits
  ocupa unos 7 Mbit/s.
* **LUFS**: la unidad de sonoridad: lo fuerte que parece un sonido, tal como lo oye el oído, lo que no
  dice la altura de sus picos. La casilla **Normalizar el volumen** de la ventana **Compilar el disco**
  lleva todo sonido que BDStyler codifica a -23 LUFS (el nivel que EBU R128 recomienda para un programa).
  Consulta [Crear el disco](09-making-the-disc.md#codificación).
* **Medidor de tamaño**: el texto y la barra, en la barra de herramientas, que dicen hasta qué punto puede
  llenarse el disco. Consulta [El medidor de tamaño](04-the-window.md#el-medidor-de-tamaño).
* **Menú**: una pantalla del disco con botones.
* **Menú emergente**: un menú que la tecla **Pop-up** del mando abre sobre un título mientras se reproduce,
  para cambiar el idioma, los subtítulos, el capítulo o el vídeo (experimental). Consulta
  [Vídeos y títulos](05-videos-and-titles.md#menú-emergente).
* **Menú principal**: el menú que se muestra al iniciar el disco (salvo que lo inicie un título) y cuando
  el espectador pulsa **Top Menu**.
* **Modo borrador**: una compilación rápida que no sigue las reglas del Blu-ray, solo para pruebas.
* **Navegación**: el botón al que lleva cada flecha del mando a distancia.
* **Nombre del volumen**: el nombre del disco, que muestra un ordenador cuando se introduce el disco.
* **Normalizar el volumen**: llevar todo sonido que BDStyler codifica al mismo nivel (-23 LUFS), para que
  el volumen no salte de un título o de un menú al siguiente. Desactivado por defecto, desde la 1.3.0.
  Consulta [el volumen del disco](05-videos-and-titles.md#el-volumen-del-disco).
* **Pase de fotos**: un título que muestra fotos una tras otra, con música si quieres (experimental). Consulta
  [Vídeos y títulos](05-videos-and-titles.md#pases-de-fotos-experimental).
* **PGS**: el formato en imágenes de los subtítulos Blu-ray. BDStyler dibuja los subtítulos de texto en
  PGS, y convierte a él los subtítulos de imágenes de los DVD y de las grabaciones de televisión
  (experimental).
* **Pista de audio**: una de las pistas de sonido de un título (un idioma, un comentario).
* **Pista de subtítulos**: uno de los juegos de subtítulos de un título.
* **Plantilla**: un proyecto ya hecho: menús ya diseñados, botones ya enlazados a huecos.
* **Proyecto**: tu trabajo en BDStyler, guardado en un archivo `.bdstyler`.
* **Reanudar la reproducción**: una acción de botón que retoma el vídeo que el espectador dejó para ir a los
  menús (experimental). Consulta [Los botones](07-buttons.md#el-botón-de-reanudar-experimental).
* **Seleccionado**: el aspecto del botón que las flechas han resaltado.
* **Simulación**: el modo del editor que se comporta como un reproductor, con el teclado como mando a
  distancia.
* **Sin pérdida**: un sonido que conserva todos los detalles de la grabación, frente a uno **con
  pérdida** como AC-3 o AAC, que descarta lo que el oído apenas nota para ocupar menos espacio. TrueHD,
  FLAC y DTS-HD Master Audio son sin pérdida. Un sonido sin pérdida ocupa mucho más espacio.
* **SRT**: el formato de archivo de subtítulos más común, un archivo de texto con tiempos.
* **Subtítulo forzado**: un subtítulo que se debe mostrar incluso cuando el espectador ha desactivado los
  subtítulos (las líneas en un idioma extranjero de una película, por ejemplo). BDStyler puede marcar una
  pista como forzada (experimental): cada imagen de ella lleva el indicador Blu-ray correspondiente. No se
  sabe si un reproductor la muestra con los subtítulos desactivados.
* **Tasa de bits AC-3**: cuánto espacio ocupa en el disco una pista de sonido convertida, en kilobits por
  segundo (kb/s). **Automática** es 192 kb/s en estéreo y 448 kb/s en 5.1; puedes elegir de 192 a
  640 kb/s en la ventana **Compilar el disco**. Consulta [Crear el disco](09-making-the-disc.md#codificación).
* **Título**: un vídeo del disco.
* **Títulos seguidos**: varios títulos que un botón reproduce uno tras otro. Consulta
  [Los botones](07-buttons.md#reproducir-títulos-seguidos).
* **Top Menu**: la tecla del mando a distancia que vuelve a mostrar el menú principal.
* **UDF**: el sistema de archivos de los discos Blu-ray y AVCHD (versión 2.50), el que contiene la imagen
  ISO.
* **WebVTT**: el formato de archivo de subtítulos del vídeo en la web, un archivo de texto con tiempos;
  BDStyler conserva el texto, la cursiva, la negrita y el subrayado.
* **Zonas seguras**: las partes de la imagen que muestra cualquier televisor; sus bordes pueden quedar
  cortados.

## Preguntas

### ¿Puede BDStyler crear un DVD?

No un DVD que lea un reproductor de DVD: BDStyler no crea discos en formato DVD-Video. Desde la 2.6.0 puede
poner un disco en alta definición en un DVD, en el formato **AVCHD** (experimental): elige **DVD-5 AVCHD** o
**DVD-9 AVCHD** en **Disco** y graba la imagen en un DVD. Un disco así necesita un reproductor Blu-ray que
lea discos AVCHD, y todavía no se ha probado en ninguno. Consulta
[Discos AVCHD en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental).

### ¿Puedo traer mi proyecto de DVDStyler?

Sí, desde la 2.11.0, como experimento: **Archivo › Abrir › Importar un proyecto de DVDStyler…** crea un proyecto
de BDStyler a partir de un archivo `.dvds` y enumera lo que no ha podido convertir tal como era. Nunca se ha
probado con un proyecto hecho por el propio DVDStyler, así que compruébalo todo antes de grabar. Consulta
[Importar un proyecto de DVDStyler](04-the-window.md#importar-un-proyecto-de-dvdstyler-experimental).

### ¿BDStyler es gratuito?

Sí. Es software libre, con la Licencia Pública General de GNU (versión 3 o posterior): puedes usarlo,
compartirlo y modificarlo. Nunca muestra publicidad y nunca envía nada por la red.

### ¿Mi disco se reproducirá en todos los reproductores Blu-ray?

Ese es el objetivo, pero todavía no se puede prometer: hasta ahora solo dos reproductores (un LG BD350 y
un Panasonic DP-UB150) han leído los discos de BDStyler. Los discos siguen las reglas del Blu-ray y los comprueban programas
independientes. Prueba un disco en tu reproductor antes de grabar muchos, y cuenta lo que ves. Un disco AVCHD
en DVD no se ha probado en ningún reproductor.

### ¿Cuánto vídeo cabe en un disco?

Depende de los vídeos. Con **Calidad estándar**, BDStyler estima el tamaño antes de compilar y lo mide al
final; el **medidor de tamaño** muestra la estimación mientras trabajas. Con **Ajustado al disco**, la
calidad se adapta para que todo quepa, y las comprobaciones te avisan cuando la imagen se resentiría. En un
DVD cabe mucho menos: a la tasa más alta de un disco AVCHD, en un DVD-5 caben unos 35 minutos de vídeo. Un menú
con un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) también ocupa espacio.

### ¿Por qué el medidor de tamaño está rayado, en ámbar o sin tamaño?

* **Rayado** (y «≤»): el tamaño es lo máximo que puede ocupar el disco, ya que BDStyler no puede saber
  antes de la conversión cuánto espacio ocupa un vídeo de calidad constante. Cuenta cada película a la
  velocidad más alta que permite el Blu-ray (16 Mbit/s en un DVD), así que el disco real suele ser mucho
  más pequeño. Con **Ajustado al disco**, la barra es lisa: los vídeos se convierten a la velocidad
  calculada para llenar el disco.
* **Ámbar**: el tamaño supera el 90 % del disco elegido, o es más de lo que contiene el disco elegido pero
  menos de lo que contendría un disco de dos capas de su misma clase (BD-50, DVD-9). Todavía no se ha
  grabado ningún disco lleno casi hasta su capacidad, así que deja algo de margen. Un vídeo ajustado a un
  disco que llena ocupa cerca del 97 % de él, así que se lee en ámbar: es lo esperado.
* **Rojo**: ni siquiera un disco de dos capas podría contenerlo.
* **— en lugar del tamaño**: un vídeo no se ha analizado, la música de un menú no tiene una duración
  conocida, o el proyecto todavía no se puede compilar. Pasa el ratón por el medidor: su información
  emergente dice cuál.

[El medidor de tamaño](04-the-window.md#el-medidor-de-tamaño) cuenta más.

### ¿Puedo grabar varias copias del mismo disco?

Sí: pon el número en **Copias** en la ventana **Grabar el disco**. BDStyler graba un disco, lo expulsa,
espera a que pongas el siguiente virgen y lo graba solo, hasta el número pedido. No vuelve a grabar por
error el disco que acaba de grabar (un disco regrabable, como un BD-RE, que sacas y vuelves a poner cuenta
como otro disco: no pongas el mismo otra vez). Consulta
[Grabar varias copias](10-burning.md#grabar-varias-copias).

### ¿Cómo compruebo un disco que grabé hace tiempo?

Abre la ventana **Grabar el disco** con la misma imagen ISO (**Archivo › Grabar una imagen ISO**), pon el
disco en la grabadora y haz clic en **Comprobar un disco**: el disco se lee y se compara con la imagen, y
no se escribe nada. Un disco grabado a partir de una carpeta del disco, sin imagen ISO, no se puede
comprobar más tarde. Consulta [Comprobar un disco](10-burning.md#comprobar-un-disco).

### ¿Puedo poner varias películas en un disco?

Sí: cada película es un título. Haz un menú con un botón para cada una, o parte de la plantilla
**Película y extras**.

### ¿Puede un botón reproducir todos los episodios seguidos?

Sí, desde la 2.11.0: dale la acción [**Reproducir títulos seguidos**](07-buttons.md#reproducir-títulos-seguidos).
Las plantillas **Serie**, **Boda**, **Viaje** y **Bebé** tienen un botón así. Todavía no se ha probado en un
reproductor de salón.

### ¿Puedo hacer un disco de fotos?

Sí, desde la 2.11.0: un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) es un título que
muestra tus fotos una tras otra, con música si quieres. Es experimental: nunca se ha probado en un reproductor
de salón.

### ¿Puedo hacer un disco que empiece la película enseguida, sin menú?

Sí: parte de la plantilla **Reproducción directa**, o marca **Reproducir al iniciar el disco** en la
película de cualquier proyecto ([Vídeos y títulos](05-videos-and-titles.md#reproducción)). La película
empieza en cuanto se introduce el disco, y la tecla **Top Menu** muestra el menú principal.

### ¿Puedo hacer un disco que reproduzca primero una introducción y luego muestre el menú?

Sí: añade la introducción como un título, selecciónala y marca **Reproducir al iniciar el disco** en su
pestaña **Título**. El disco reproduce la introducción en cuanto se introduce y luego muestra el menú
principal, que es lo que dice **Al final** de la introducción por defecto. Solo un título inicia el
disco; desmarcar la casilla devuelve el inicio al menú principal. El mando no se bloquea durante la
introducción, así que, según el reproductor, el espectador podría saltársela. Ningún disco que se inicie
con un título se ha probado todavía en un reproductor.

### ¿Puedo elegir el nombre del disco?

En un ordenador, el disco se llama `BDSTYLER` (**Archivo › Información** lo muestra) y la ventana todavía no
tiene ningún ajuste para ello. El editor de Android sí lo tiene (**Etiqueta del volumen**), y la
[guía avanzada](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(en inglés) explica cómo cambiarlo en el archivo del proyecto.

### ¿Puede un menú mostrar un vídeo de fondo?

Sí, desde la 2.8.0: elige **Vídeo en bucle** como fondo del menú. Es **experimental y nunca se ha probado en un
reproductor**. El sonido del vídeo no se usa: el menú solo reproduce su música. Un menú así ocupa espacio en el
disco y tarda unos minutos en crearse. Consulta [Un vídeo de fondo](06-menus.md#un-vídeo-de-fondo).

### La tecla Pop-up no hace nada en mi reproductor

* La tecla solo funciona **mientras se reproduce un título**, y solo en un título que tiene un
  [menú emergente](05-videos-and-titles.md#menú-emergente): el panel izquierdo escribe **menú emergente** en
  su línea. El menú necesita un botón visible, y el disco tiene que haberse compilado después de crear el
  menú.
* Prueba las otras teclas. Muchos mandos tienen una tecla **Pop-up Menu**; otros tienen una sola tecla para
  los dos menús, **TOP MENU / POP-UP MENU**, que abre el menú emergente mientras se reproduce el título.
* Vuelve a leer las comprobaciones de la ventana **Compilar el disco**: dicen cuándo el menú no tiene ningún
  botón visible, y cuándo un vídeo se copia con un tamaño distinto del menú (un reproductor puede entonces
  no mostrar el menú).
* **Los menús emergentes son experimentales**: unos programas los vuelven a leer en los discos de BDStyler, y
  **se han probado en muy pocos reproductores**. Si el tuyo no muestra nada, o muestra mal el menú, por
  favor, comunícalo con la marca y el modelo del reproductor (**Informar de un problema…**, en **Archivo ›
  Ayuda**). Si funciona, dilo también.

### ¿Puedo ver el disco en un ordenador?

VLC reproduce los vídeos de una carpeta de disco, de una imagen ISO o de un disco grabado, con sus pistas
de sonido y sus subtítulos; no maneja todos los tipos de menús Blu-ray. Los programas comerciales de
reproducción de Blu-ray muestran los menús.

### ¿Puedo llevar mi proyecto a otro ordenador?

Sí. Copia la carpeta del proyecto con sus vídeos (guarda los vídeos en la carpeta del proyecto, o en
carpetas dentro de ella). En el otro ordenador, abre el proyecto: si no se encuentra un archivo, BDStyler
ofrece buscarlo en una carpeta.

### ¿Debo elegir 1080 o 720p como formato de vídeo?

1080, salvo que tengas una razón. Es el formato de casi todos los discos que se han probado, y todo reproductor
Blu-ray lo lee. **720p es experimental**: BDStyler escribe un disco así y las comprobaciones lo releen,
pero **un disco 720p se ha reproducido en un reproductor, solo en parte, a 50 imágenes por segundo únicamente**
(arrancó y la película se reprodujo; nada más se comprobó), así que nadie puede decir que el tuyo
se reproducirá. Elígelo para experimentar, o si una fuente o un reproductor lo pide, y prueba el disco en
tu reproductor antes de grabar muchos. Cambiar el formato en la ventana **Compilar el disco** convierte los
menús y pasa la velocidad de imagen a la del mismo tipo (25 pasa a 50, 29,97 pasa a 59,94), en un solo
paso que **Ctrl+Z** deshace. Consulta [Crear el disco](09-making-the-disc.md#codificación).

### ¿Por qué mi sonido DTS (o TrueHD, o FLAC) se convierte a Dolby Digital?

Porque es lo que BDStyler siempre ha hecho, y todo reproductor Blu-ray lee Dolby Digital (AC-3). Una pista
DTS o sin pérdida se convierte a AC-3, 5.1 a partir de seis canales, estéreo por debajo, a la **Tasa de
bits AC-3** del disco (192 kb/s en estéreo y 448 kb/s en 5.1 salvo que elijas otra). Parte de la calidad
de un sonido sin pérdida se pierde en la conversión.

Para conservar el sonido, selecciona la pista en la tabla **Pistas de audio** del título y elige **Sonido
original (experimental)** en **Sonido de la pista seleccionada**. Una pista DTS o TrueHD se copia entonces
(un TrueHD con un núcleo AC-3 que BDStyler le añade), y otra sin pérdida se escribe como LPCM. Es
**experimental: solo un reproductor ha reproducido un disco hecho
así** (un Panasonic DP-UB150, con una pista DTS 5.1 y otra LPCM 5.1, con el sonido enviado a un
televisor), y ni siquiera se ha podido probar DTS-HD Master Audio donde se construye BDStyler; la copia de
un TrueHD no se ha probado en ningún reproductor. Esos
sonidos ocupan mucho espacio, que entonces falta a la imagen, y el medidor de tamaño puede decir **no
cabe** porque el espacio de una pista DTS-HD Master Audio o TrueHD se estima por arriba. Si el formato Blu-ray no
puede llevar un sonido tal cual (mono, 44,1 kHz, E-AC-3…), se convierte de todos modos y la pista dice por
qué. En un disco en DVD (AVCHD), una pista DTS se convierte siempre a AC-3, y una sin pérdida se escribe
como LPCM a 48 kHz como máximo (un TrueHD 7.1 de 24 bits, que el LPCM no admite, pasa a ser AC-3). Consulta [Vídeos y
títulos](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original).

### ¿Por qué mi sonido Dolby Digital se codifica de nuevo cuando normalizo el volumen?

Porque un sonido que se **copia** no se puede ajustar: sus muestras se escriben en el disco exactamente
como las tiene el archivo. Con **Normalizar el volumen** marcada en la ventana **Compilar el disco**
(desde la 1.3.0), una pista Dolby Digital (AC-3) que sigue las reglas, y que BDStyler copiaría, se
decodifica, se lleva a -23 LUFS y se codifica de nuevo como AC-3, con una **pequeña pérdida de calidad**.
Las comprobaciones nombran cada una de estas pistas, y la tasa a la que se codifica. Desmarca la casilla y
la pista se copia otra vez, como siempre.

Un sonido que **conservas tal cual** (el sonido original de una pista: DTS, TrueHD, LPCM, o una pista Dolby
Digital que has elegido conservar) nunca se toca, y las comprobaciones dicen que el disco no es uniforme
para él. El nivel se verificó con una medición por software, a unos 1 LU; todavía no se ha probado en un
reproductor. Consulta [el volumen del disco](05-videos-and-titles.md#el-volumen-del-disco).

### ¿BDStyler necesita conexión a internet?

No. Los comandos de **Ayuda** abren páginas en tu navegador, y eso es todo.

### Mis vídeos están en 4K o a 60 imágenes por segundo: ¿puedo usarlos?

Sí: se convierten a Full HD a la velocidad de imagen del disco, 23,976 imágenes por segundo salvo que
elijas otra. La imagen sigue siendo nítida; los movimientos rápidos pueden verse un poco menos fluidos que
en el original. Para vídeos a 30 o 60 imágenes por segundo (o 25 o 50), elige **Fotogramas** 29,97 (o 25)
en la ventana **Compilar el disco**, que sugiere la velocidad que conviene a tus vídeos: un vídeo a 60
conserva entonces una imagen de cada dos en un disco a 29,97, de forma regular, mientras que solo
conserva dos de cada cinco, de forma desigual, en un disco a 23,976. Un disco a 25 o 29,97 se escribe como
1080i, que se ha probado solo en parte en un único reproductor
(arrancó y la película se reprodujo; nada más se comprobó); la opción experimental **1080i nativo** de un
título puede conservar allí todo el movimiento de un vídeo a 50 o 60 imágenes por segundo (consulta
[Vídeos y títulos](05-videos-and-titles.md#reproducción)).

Volver al [contenido](README.md).
