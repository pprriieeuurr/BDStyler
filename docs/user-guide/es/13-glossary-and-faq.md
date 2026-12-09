# 13. Glosario y preguntas

## Glosario

* **16:9**: la forma de una imagen panorámica, 16 unidades de ancho por 9 de alto. Los menús y los vídeos
  Blu-ray son 16:9 (1920 × 1080 píxeles).
* **AC-3** (Dolby Digital): el formato de sonido que BDStyler da a las pistas de sonido que convierte, que
  leen todos los reproductores Blu-ray, en estéreo o en 5.1.
* **Acción**: lo que hace un botón cuando el espectador lo valida: reproducir un título, mostrar un menú,
  elegir una pista de sonido…
* **Activado**: el aspecto de un botón en el momento en que se pulsa **OK**.
* **Análisis**: lo que BDStyler averigua de un vídeo cuando se añade: duración, imagen, sonido,
  subtítulos, capítulos. Se indica con ✓, ↻, ✗, ? u ○.
* **BD-25**, **BD-50**: Blu-ray vírgenes de 25 GB (una capa) y de 50 GB (dos capas).
* **BD-R**: un Blu-ray que se escribe una vez. **BD-RE**: uno que se puede borrar y volver a escribir.
* **BDMV**: la carpeta que contiene un disco Blu-ray: sus vídeos, sus menús y sus listas de reproducción.
* **Botón**: un elemento de un menú que el espectador puede resaltar y validar.
* **Botón predeterminado**: el botón resaltado cuando aparece un menú.
* **Capítulo**: un punto de un título al que el espectador puede saltar.
* **Carpeta del disco**: la carpeta donde la compilación escribe el disco (`BDMV` y `CERTIFICATE`).
* **Combinación de colores**: uno de los tres juegos de colores de una plantilla.
* **Compilar**: crear el disco en el disco duro: convertir los vídeos, dibujar los menús y los
  subtítulos, escribir la carpeta del disco y la imagen ISO.
* **CRF**: el ajuste de la calidad del vídeo: 19 para **Calidad estándar**, 17 para **Alta calidad**.
  Cuanto más bajo, más fino y más grande.
* **Diagnóstico**: la comprobación de un disco terminado, con comprobaciones que no dependen de cómo se
  escribió.
* **Entrelazado**: una forma antigua de grabar, por medias imágenes, que usaban las videocámaras antiguas
  y la televisión.
* **ffmpeg**, **ffprobe**: los programas libres que BDStyler usa para leer y convertir los vídeos.
* **Fotogramas por segundo**: el número de imágenes por segundo de un vídeo. Un disco de BDStyler se
  reproduce a 23,976.
* **Full HD**: una imagen de 1920 × 1080 píxeles.
* **Grabar**: escribir una imagen ISO en un disco virgen. **Grabadora**: la unidad que lo hace.
* **H.264**: el formato de vídeo de los discos que crea BDStyler, convertido por x264.
* **Hueco**: un título de una plantilla que espera su vídeo.
* **Imagen ISO**: un solo archivo que contiene todo un disco, listo para grabar.
* **libbluray**: una biblioteca libre que lee discos Blu-ray, usada por VLC y por el diagnóstico de
  BDStyler.
* **Menú**: una pantalla del disco con botones.
* **Menú principal**: el menú que se muestra al iniciar el disco y cuando el espectador pulsa **Top
  Menu**.
* **Modo borrador**: una compilación rápida que no sigue las reglas del Blu-ray, solo para pruebas.
* **Navegación**: el botón al que lleva cada flecha del mando a distancia.
* **Nombre del volumen**: el nombre del disco, que muestra un ordenador cuando se introduce el disco.
* **PGS**: el formato en imágenes de los subtítulos Blu-ray. BDStyler dibuja los subtítulos de texto en
  PGS.
* **Pista de audio**: una de las pistas de sonido de un título (un idioma, un comentario).
* **Pista de subtítulos**: uno de los juegos de subtítulos de un título.
* **Plantilla**: un proyecto ya hecho: menús ya diseñados, botones ya enlazados a huecos.
* **Proyecto**: tu trabajo en BDStyler, guardado en un archivo `.bdstyler`.
* **Seleccionado**: el aspecto del botón que las flechas han resaltado.
* **Simulación**: el modo del editor que se comporta como un reproductor, con el teclado como mando a
  distancia.
* **SRT**: el formato de archivo de subtítulos más común, un archivo de texto con tiempos.
* **Título**: un vídeo del disco.
* **Top Menu**: la tecla del mando a distancia que vuelve a mostrar el menú principal.
* **UDF**: el sistema de archivos de los discos Blu-ray (versión 2.50), el que contiene la imagen ISO.
* **Zonas seguras**: las partes de la imagen que muestra cualquier televisor; sus bordes pueden quedar
  cortados.

## Preguntas

### ¿Puede BDStyler crear un DVD?

No: solo Blu-ray. Un reproductor de DVD no puede leer un Blu-ray.

### ¿BDStyler es gratuito?

Sí. Es software libre, con la Licencia Pública General de GNU (versión 3 o posterior): puedes usarlo,
compartirlo y modificarlo. Nunca muestra publicidad y nunca envía nada por la red.

### ¿Mi disco se reproducirá en todos los reproductores Blu-ray?

Ese es el objetivo, pero todavía no se puede prometer: hasta ahora solo un reproductor (un LG BD350) ha
leído los discos de BDStyler. Los discos siguen las reglas del Blu-ray y los comprueban programas
independientes. Prueba un disco en tu reproductor antes de grabar muchos, y cuenta lo que ves.

### ¿Cuánto vídeo cabe en un disco?

Depende de los vídeos. Con **Calidad estándar**, BDStyler estima el tamaño antes de compilar y lo mide al
final. Con **Ajustado al disco**, la calidad se adapta para que todo quepa, y las comprobaciones te avisan
cuando la imagen se resentiría.

### ¿Puedo poner varias películas en un disco?

Sí: cada película es un título. Haz un menú con un botón para cada una, o parte de la plantilla
**Película y extras**.

### ¿Puedo hacer un disco que empiece la película enseguida, sin menú?

Sí: parte de la plantilla **Reproducción directa**. La película empieza en cuanto se introduce el disco,
y la tecla **Top Menu** muestra su menú.

### ¿Puedo elegir el nombre del disco?

En BDStyler 1.0 en un ordenador, el disco se llama `BDSTYLER` y la interfaz todavía no tiene ningún
ajuste para ello. El editor de Android sí lo tiene (**Etiqueta del volumen**), y la
[guía avanzada](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
(en inglés) explica cómo cambiarlo en el archivo del proyecto.

### ¿Puede un menú mostrar un vídeo de fondo?

Todavía no: un menú tiene un fondo fijo (un color o una imagen), y puede reproducir música.

### ¿Puedo ver el disco en un ordenador?

VLC reproduce los vídeos de una carpeta de disco, de una imagen ISO o de un disco grabado, con sus pistas
de sonido y sus subtítulos; no maneja todos los tipos de menús Blu-ray. Los programas comerciales de
reproducción de Blu-ray muestran los menús.

### ¿Puedo llevar mi proyecto a otro ordenador?

Sí. Copia la carpeta del proyecto con sus vídeos (guarda los vídeos en la carpeta del proyecto, o en
carpetas dentro de ella). En el otro ordenador, abre el proyecto: si no se encuentra un archivo, BDStyler
ofrece buscarlo en una carpeta.

### ¿BDStyler necesita conexión a internet?

No. Los comandos de la pestaña **Ayuda** abren páginas en tu navegador, y eso es todo.

### Mis vídeos están en 4K o a 60 imágenes por segundo: ¿puedo usarlos?

Sí: se convierten a Full HD a 23,976 imágenes por segundo. La imagen sigue siendo nítida; los movimientos
rápidos pueden verse un poco menos fluidos que en el original.

Volver al [contenido](README.md).
