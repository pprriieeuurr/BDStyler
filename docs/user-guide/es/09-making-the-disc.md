# 9. Crear el disco

**Compilar** convierte el proyecto en un disco de verdad, en tu disco duro: los vídeos se convierten al
formato Blu-ray, se dibujan los menús y los subtítulos, y se escriben los archivos del disco, que después
se reúnen en una imagen ISO lista para grabar. Todavía no se graba nada.

Abre la ventana **Compilar el disco** con **Compilar** en la barra de herramientas, **Archivo › Compilar el
disco** o **Ctrl+Mayús+B**. Guarda antes tu proyecto: BDStyler guarda una copia de tus cambios antes de
compilar, pero un proyecto guardado es más seguro.

![La ventana Compilar el disco una vez escrito el disco: las comprobaciones, el registro y los botones que abren la carpeta, diagnostican o graban el disco](../../images/es/compile-dialog.webp)

## Salida

* **Carpeta del disco**: la carpeta donde se escribe el disco. Debe estar vacía o no existir todavía;
  BDStyler propone un nombre libre junto al proyecto, o en la carpeta que hayas elegido para tus discos.
  Contendrá dos carpetas, `BDMV` y `CERTIFICATE`: el disco, exactamente como se grabará. La **estrella**
  junto a **Examinar…** recuerda la carpeta que contiene esta (una carpeta vacía que hayas elegido se
  recuerda ella misma, y el disco va dentro): los próximos discos se proponen en ella (un segundo clic
  vuelve junto al proyecto). Esa carpeta también se elige en **Archivo › Preferencias**, en **Discos
  compilados**.
* **Crear también una imagen ISO (UDF 2.50, releída y verificada)**: el disco reunido en un solo archivo
  `.iso`, el que se graba. Déjala marcada. Una vez hecha la imagen, BDStyler la vuelve a leer para
  comprobarla. También es lo que permite comprobar más tarde un disco grabado ([Comprobar un
  disco](10-burning.md#comprobar-un-disco)). BDStyler recuerda tu elección para los próximos discos.
* **Imagen ISO**: dónde va la imagen, propuesta junto a la carpeta del disco.
* **Grabar el disco al final de la compilación**: márcala para grabar sin esperar, si ya hay un disco
  virgen en la grabadora (consulta [Grabar](10-burning.md)).

## Codificación

Estos ajustes se guardan con el proyecto.

* **Disco**: **BD-25 (25 GB, una capa)**, **BD-50 (50 GB, dos capas)** o, desde la 2.6.0, **DVD-5 AVCHD
  (4,7 GB, una capa)** o **DVD-9 AVCHD (8,5 GB, dos capas)**, para crear el disco en un DVD (experimental,
  consulta [Discos AVCHD en DVD](#discos-avchd-en-dvd-experimental)): el disco virgen que vas a grabar.
  BDStyler comprueba que el disco puede contenerlo todo.
* **Vídeo**: cómo se convierten los vídeos.
  * **Calidad estándar (CRF 19)**: una calidad constante, muy buena, con los ajustes Blu-ray de x264. El
    tamaño depende de los vídeos. Casi siempre la opción correcta.
  * **Alta calidad (CRF 17)**: una imagen todavía más fiel, y archivos más grandes.
  * **Ajustado al disco**: BDStyler calcula la calidad que llena el disco elegido, sin pasarse. Útil
    cuando los vídeos son largos: tres horas de vídeo en un BD-25, por ejemplo. Las comprobaciones te
    avisan si la calidad se volviera demasiado baja para la alta definición.
* **Formato de vídeo**: **1080 (1920 × 1080)**, el formato de los discos Blu-ray, o **720p (1280 × 720),
  experimental**. **Un reproductor ha reproducido un disco 720p solo en parte, a 50 imágenes por segundo únicamente** (el disco
  arrancó y la película se reprodujo; nada más se comprobó): 23,976 y 59,94 **todavía no se han probado en un
  reproductor**, así que quédate con 1080 para un disco del que dependes. En un disco 720p las películas y los menús son de 1280 × 720 y progresivos, a
  23,976, 50 o 59,94 imágenes por segundo; no hay 1080i nativo (la opción **Desentrelazado** del título
  sigue funcionando), y un vídeo solo se copia sin recodificar si ya es de 1280 × 720, progresivo, a la
  velocidad del disco (también experimental). Elegir el formato cambia tres cosas **en un solo paso** para
  **Ctrl+Z** (cierra antes la ventana): el formato, la velocidad de imagen (a la de la misma cadencia en el
  formato nuevo: 25 pasa a 50, 29,97 pasa a 59,94, 23,976 se queda igual, y a la inversa) y **todos los
  menús**, convertidos al tamaño del disco con sus elementos. La barra de estado dice lo que se ha hecho.
* **Fotogramas**: el número de imágenes por segundo de todo el disco. En un disco 1080, **23,976** (la
  cadencia del cine), **25** o **29,97**; en un disco 720p, **23,976**, **50** o **59,94**. La lista
  sigue al formato de vídeo. Elige la velocidad de la mayoría de tus vídeos: un vídeo a otra velocidad se
  convierte, lo que repite o se salta imágenes, y las comprobaciones dicen cuántas para cada título (en un
  disco 720p, un vídeo a 25 o 29,97 pasa a 50 o 59,94, con cada imagen dos veces). Una excepción: un vídeo
  1080p a 50 o 59,94 cuya copia fuerzas en un Blu-ray ([Vídeos y títulos](05-videos-and-titles.md#reproducción)) no se
  convierte. Bajo la lista,
  BDStyler indica la velocidad que conviene a tus vídeos cuando no es la elegida (un vídeo a 50 o 60
  imágenes por segundo cuenta como uno a 25 o 30), con un botón para usarla. BDStyler nunca cambia la
  velocidad por sí solo, salvo cuando cambias el formato de vídeo del disco: entonces toma la de la misma
  cadencia. Un disco a 25 o 29,97 se escribe como 1080i, **probado solo en parte en un único reproductor** (el disco arrancó y la película se
  reprodujo; nada más se comprobó); quédate
  con 23,976 para un disco del que dependes, a menos que tus vídeos sean de 25 o 30. La elección es un
  paso de **Ctrl+Z** (cierra antes la ventana). Un proyecto que contiene una velocidad que BDStyler no
  puede escribir en su formato (24, por ejemplo, o 25 en un disco 720p) la muestra como **no admitida** y
  no se puede compilar hasta que elijas una de la lista. Consulta también [la velocidad de imagen del
  disco](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) y [los discos
  720p](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (en inglés).
* **Subtítulos**: el aspecto de todos los subtítulos dibujados a partir de texto, a la derecha de la
  ventana, con una vista previa de un ejemplo de dos líneas que sigue cada elección: el **Tamaño**
  (**Pequeños**, **Normales**, **Grandes**), el **Color** (**Blancos**, **Amarillos**), el **Contorno**
  (**Fino**, **Normal**, **Grueso**: el grosor de la línea negra alrededor de las letras) y el **Margen**
  (**Reducido**, **Normal**, **Grande**: la distancia al borde inferior de la imagen, y al borde superior
  para un subtítulo colocado allí; la línea de puntos de la vista previa es la zona segura de los títulos,
  dentro de la cual se quedan los subtítulos con la fuente habitual: con una fuente propia, elige un margen
  mayor si sus acentos o sus trazos descendentes salen de ella), y una casilla, **Fondo detrás del texto
  (experimental)**: un cuadro negro, opaco al 60 %, detrás de cada línea, que se ve en la vista previa (el
  texto sube el relleno del cuadro, así que el cuadro se queda en el margen elegido, y las líneas son más
  estrechas en dos veces ese relleno, así que un subtítulo largo puede ocupar una fila más). La lista
  **Fuente** ofrece las fuentes instaladas en tu ordenador, después de **Fuente predeterminada** (la
  sans-serif habitual, que usaron todos los discos anteriores). Una fuente que le falta a tu ordenador,
  porque el proyecto se hizo en otro, sigue elegida en la lista como **ausente**, y las comprobaciones dicen
  que los subtítulos se dibujarán con la fuente habitual; elige otra, o abre el proyecto en un ordenador que
  la tenga (el proyecto conserva el nombre). Cada elección es un paso de **Ctrl+Z**. Los subtítulos copiados
  de un vídeo Blu-ray, y los subtítulos de imágenes convertidos de un DVD o de una grabación de televisión
  (experimental, desde la 1.5.0), conservan su propio aspecto. El contorno, el margen y la fuente todavía no se
  han probado en un reproductor, y **el fondo es experimental**: sus imágenes son más grandes y su negro es
  una de las opacidades parciales de la paleta del flujo, dos cosas con las que no se ha probado ningún
  reproductor (las comprobaciones lo dicen cuando está activado). Con el aspecto habitual, **Normal** y sin
  fondo, el disco es el que hacían todas las versiones anteriores.
* **Tasa de bits AC-3**: cuánto espacio ocupa cada sonido que BDStyler **convierte** a Dolby Digital
  (AC-3). **Automática (192 / 448 kb/s)**, la opción por defecto, escribe lo que BDStyler siempre ha
  escrito: 192 kb/s para una pista estéreo y 448 kb/s para una 5.1. Las demás opciones, de **192 kb/s** a
  **640 kb/s** (el máximo que permite un Blu-ray), fijan la tasa de todas las pistas convertidas. Una tasa
  más alta conserva más del sonido y quita más espacio a la imagen; una tasa por encima de 448 kb/s no
  aporta nada en una pista estéreo. Solo la siguen las pistas convertidas y el núcleo AC-3 de un TrueHD conservado (640 kb/s en 5.1 en
  automático): una pista AC-3 que se copia tal cual conserva su propia tasa, y la música de los menús se queda en 192 kb/s. El medidor de tamaño sigue
  la elección. Es un paso de **Ctrl+Z** (cierra antes la ventana). Para conservar el sonido original de una
  pista en lugar de convertirlo, consulta [el sonido de una
  pista](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original) (experimental).
* **Normalizar el volumen (EBU R128, -23 LUFS)** (desde la 1.3.0): si la has marcado, todo sonido que
  BDStyler **codifica** se lleva al mismo nivel, de modo que pasar de un título a otro, o de un menú a su
  película, no obligue a tocar el volumen. BDStyler mide primero cada sonido y luego lo sube o lo baja en
  una cantidad fija, nunca más de lo que evita que sus picos saturen (una pista que no puede llegar al
  nivel, o que no se puede medir, lo dice en el registro de la compilación, entre sus advertencias, una vez
  medido el sonido: las comprobaciones previas no pueden saberlo). Está **desactivada por defecto**: un
  disco hecho sin ella se escribe exactamente como siempre. Tres cosas que conviene saber:
  * **Un sonido que se conserva tal cual nunca se toca**: una pista DTS, TrueHD o LPCM conservada como original,
    o una pista Dolby Digital que has elegido conservar, se queda en su propio nivel, y las comprobaciones
    nombran cada una.
  * **Una pista Dolby Digital (AC-3) que se copiaría se codifica de nuevo**, con una pequeña pérdida de
    calidad, porque una copia no se puede ajustar. Las comprobaciones nombran cada pista, con la tasa a la
    que se codifica.
  * **La compilación tarda más**: cada sonido se lee una vez más para medirlo (unos 25 segundos para una
    hora de estéreo, 2,5 minutos para dos horas de 5.1).

  El nivel se **verificó con una medición por software** (el medidor `ebur128` de ffmpeg, a unos 1 LU del
  objetivo) y el resultado **todavía no se ha probado en un reproductor**: haz primero un disco regrabable
  o una carpeta si dependes de él. El medidor de tamaño y las comprobaciones siguen la elección. Es un
  paso de **Ctrl+Z** (cierra antes la ventana). Consulta también [el volumen del
  disco](05-videos-and-titles.md#el-volumen-del-disco).
* **Modo borrador: codificación rápida, NO conforme (para pruebas)**: convierte mucho más rápido, pero sin
  seguir las reglas del Blu-ray. Útil para comprobar un proyecto rápidamente en un ordenador; **no grabes
  nunca un borrador**: BDStyler no lo ofrece para grabar.

No hace falta abrir esta ventana para ver lo que los ajustes **Disco** y **Vídeo** hacen con el tamaño,
ni para cambiarlos: el **medidor de tamaño** de la barra de herramientas muestra, mientras editas, lo máximo
que puede ocupar el disco, y su menú elige el disco y la calidad del vídeo, en los mismos ajustes del
proyecto. Cuenta cada vídeo a su velocidad más alta, así que es un máximo, nunca una promesa, y se vuelve
ámbar a partir del 90 % del disco ([El medidor de tamaño](04-the-window.md#el-medidor-de-tamaño)). Está
atenuado mientras esta ventana está abierta. El medidor también cuenta el sonido a la tasa que tendrá en
el disco: elige una **Tasa de bits AC-3** más alta, o conserva el sonido original de una pista DTS (no en un
DVD, donde se convierte), y la cifra sube. El espacio de una pista DTS-HD Master Audio se estima por arriba
(consulta [el sonido de una pista](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original)),
así que el medidor puede decir que un disco no cabe cuando sí cabría.

## Discos AVCHD en DVD (experimental)

Desde la 2.6.0, **Disco** puede ser **DVD-5 AVCHD** o **DVD-9 AVCHD**: el disco es entonces un disco
**AVCHD**, en alta definición en un DVD, con las mismas imágenes y los mismos menús que un disco Blu-ray.

> [!WARNING]
> **Ningún disco AVCHD creado por BDStyler se ha probado en ningún reproductor.** Hace falta un
> **reproductor Blu-ray que lea discos AVCHD**: un reproductor de DVD no puede reproducirlo. Las
> comprobaciones de la ventana **Compilar el disco** lo dicen, y el disco que se muestra en la parte superior
> de la ventana está en ámbar. Prueba un disco así en tu reproductor antes de contar con él.

Los menús, los menús de capítulos, los menús emergentes y los subtítulos funcionan como en un disco Blu-ray,
y el disco también puede ser 720p. Las diferencias:

* **Tasas de bits**: el vídeo a 16 Mbit/s como máximo, y el flujo completo (vídeo, sonido y subtítulos) a
  18 Mbit/s como máximo. Un vídeo que pediste copiar sin recodificar se convierte de todos modos cuando su
  tasa media, o la tasa máxima que anuncia, supera los 16 Mbit/s, a menos que
  [fuerces la copia](05-videos-and-titles.md#reproducción). Un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) de
  un menú se convierte a 8 Mbit/s como máximo (10 en un disco Blu-ray).
* **Sonido**: AC-3 o LPCM, a 48 kHz. Una pista DTS que pediste conservar se convierte a AC-3, un TrueHD se
  escribe como LPCM (como AC-3 si es un 7.1 de 24 bits, que el LPCM no admite), y una pista LPCM de 96 o 192 kHz
  se escribe a 48 kHz; las comprobaciones lo dicen.
* **Espacio**: 4,7 GB en un DVD-5, 8,5 GB en un DVD-9. A la tasa más alta, en un DVD-5 caben unos 35 minutos
  de vídeo. **Ajustado al disco** llena el DVD.

La compilación escribe la misma carpeta del disco (`BDMV` y `CERTIFICATE`) y el mismo tipo de imagen ISO
(UDF 2.50) que para un disco Blu-ray, con los archivos marcados como AVCHD; los programas de reproducción
que usan libbluray lo abren. Para grabarlo, consulta [Un DVD](10-burning.md#un-dvd-experimental).

## Las comprobaciones

Antes de que hagas clic en **Compilar**, la lista **Comprobaciones** dice lo que BDStyler ha encontrado,
línea por línea:

* **✗**, en rojo: un **error**. El disco no se puede crear hasta que lo corrijas. La línea dice qué y
  dónde.
* **⚠**: una **advertencia**. El disco se puede crear, pero algo no será como quizá esperas: un vídeo cuyos
  fotogramas por segundo se convierten, una pista de sonido que pierde calidad, un botón oculto, un menú
  con música o con un vídeo de fondo, un menú emergente, un pase de fotos o un botón **Reanudar la
  reproducción** (todos experimentales), un tamaño por encima del 90 % del disco elegido (todavía no se ha grabado ningún disco lleno casi hasta su capacidad)…
* **✓**: una buena noticia, como que el tamaño cabe en el disco elegido con espacio de sobra.

La lista también dice cómo se convertirán los vídeos y cuánto espacio puede ocupar el disco, comparado
con el espacio libre de tu disco duro.

Los errores que más probablemente encontrarás, y qué hacer:

| Error | Qué hacer |
|---|---|
| Un título no tiene vídeo | llena el hueco (**Añadir vídeos…**, a la derecha de **Comprobaciones**, cierra la ventana y pide los archivos), o haz clic en **Quitar los huecos vacíos** encima de los títulos |
| Un menú no tiene ningún botón | añade un botón: un menú de disco necesita al menos uno |
| Un elemento se sale del marco del menú | vuelve a meterlo en el marco del menú (el tamaño del disco) |
| Un menú no tiene el tamaño del disco | haz clic en una parte vacía del menú y luego en **Convertir al formato del disco** en la pestaña **Propiedades** (o cambia el formato de vídeo en la ventana Compilar, que convierte todos los menús) |
| Dos botones de un menú emergente se solapan | sepáralos: el formato de los discos no lo permite |
| La zona de un botón, con su [texto separado](07-buttons.md#el-texto-separado-de-la-imagen), se solapa con otro botón | sepáralos |
| Falta un archivo (vídeo, subtítulos, música, vídeo de fondo de un menú, foto de un pase de fotos) | vuelve a ponerlo en su sitio, o elígelo de nuevo |
| No se encuentra ffmpeg | consulta [Instalar ffmpeg](02-installing.md#instalar-ffmpeg) |

La [referencia de las comprobaciones](../../reference/checks.md) (en inglés) enumera cada mensaje.

## Compilar

Haz clic en **Compilar**. La parte **Progreso** muestra el porcentaje, el paso en curso (la conversión de
cada título, el dibujo de los menús y los subtítulos, la escritura del disco, la creación de la imagen, su
relectura), el tiempo transcurrido y una estimación del tiempo restante. El registro de debajo anota cada
paso. En una pantalla pequeña, la ventana se abre sin superar la pantalla, y si la pantalla no puede
mostrar los ajustes junto con el progreso, los ajustes se ocultan en cuanto empieza la compilación, para
que el progreso, el registro y los botones sigan a la vista.

* La conversión de los vídeos es la parte larga: cuenta más o menos con lo que duran los vídeos, más en
  un ordenador modesto o en alta calidad. Cada menú con un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo)
  también se convierte, en unos minutos: el registro dice *Codificando el menú con vídeo de fondo «…»
  (unos minutos)…*.
* Un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) (experimental, desde la 2.11.0) se
  convierte primero en un vídeo (*Pase de fotos «…»: foto 3 de 40*, y luego su música), que después se codifica
  como los demás. Esto ocupa algo de espacio para un archivo temporal en la carpeta del disco. **No se ha
  probado en un reproductor de salón.**
* Puedes seguir haciendo otras cosas. BDStyler se niega a cerrarse mientras compila. Si hay otra ventana
  en primer plano cuando termina la compilación, BDStyler llama tu atención (en Windows, su botón parpadea
  en la barra de tareas), salvo que la grabación empiece sola.
* **Cancelar la compilación** se detiene enseguida y borra lo que se ha escrito. Cerrar la ventana pide
  confirmación antes.
* Cuando un botón muestra una **miniatura de vídeo** (experimental, desde la 2.2.0), lo primero que se hace
  es tomar las imágenes de los vídeos: una pequeña ventana, **Extrayendo las miniaturas…**, con un botón
  **Cancelar**, muestra el trabajo y la ventana no se puede cerrar mientras tanto. **Cancelar** ahí lo
  detiene antes de hacer nada, y la ventana queda como estaba. Una imagen que no se puede tomar (el vídeo ya
  no está, ffmpeg falla o no responde) deja el símbolo de reproducción en su botón y se dice en el
  registro. Después, el registro dice cuántas se tomaron: *Miniaturas de vídeo: 3 extraídas, 1 conservada
  con el símbolo de reproducción.* Las imágenes se toman antes de las últimas comprobaciones de la
  compilación, así que una compilación que se rechaza después ya las ha tomado. **Nada de esto se ha
  probado todavía en un reproductor** ([Las miniaturas de vídeo](07-buttons.md#las-miniaturas-de-vídeo)).
* El registro dice también lo que han perdido los **subtítulos**, cuando se ha perdido algo (y nada cuando no).
  Una pista con un **desfase** (desde la 1.5.0) que empuja subtítulos antes del inicio del vídeo, o hasta su
  final o más allá, no los graba, y dice cuántos: *3 subtítulos empujados fuera del vídeo por el desfase de
  -1500 ms: no grabados* para una pista dibujada a partir de un texto, *3 pantallas…* para una pista PGS
  copiada del vídeo, *3 antes del inicio del vídeo* para una pista de DVD o de televisión convertida. Las
  mismas frases están en las advertencias que la ventana muestra al final. Los subtítulos que no se han empujado, y
  una pista sin desfase, no añaden nada.

Al final, la ventana indica **Terminado.** y compara el tamaño real del disco con el disco elegido: si un
disco es demasiado grande para una sola capa (BD-25, DVD-5), se indica, con el consejo de grabarlo en un
disco de dos capas (BD-50, DVD-9).

* **Abrir la carpeta** muestra la carpeta del disco.
* **Diagnosticar el disco** cierra esta ventana y comprueba el disco (ver más abajo). Para grabarlo después,
  usa **Archivo › Grabar una imagen ISO**.
* **Grabar el disco…** graba la imagen ISO (consulta [Grabar](10-burning.md)), en tantos discos como
  pidas ([Grabar varias copias](10-burning.md#grabar-varias-copias)). Sin imagen ISO, graba en su lugar la
  carpeta del disco, mediante una imagen temporal que BDStyler escribe primero y borra después
  ([Grabar una carpeta](10-burning.md#grabar-una-carpeta)).

Si algo falla, la ventana indica **Error.** y el motivo, en el registro; no se conserva nada escrito a
medias. Si solo ha fallado la imagen ISO, se conserva la carpeta del disco. Tras un error o una cancelación,
**Volver a los ajustes** vuelve a abrir la ventana con las mismas opciones; si se ha conservado la carpeta del
disco, propone una libre a su lado.

## Comprobar el disco

El **diagnóstico** vuelve a leer un disco terminado con comprobaciones propias, que no dependen del código
que lo escribió, y después lo abre con **libbluray**, la biblioteca que usan muchos reproductores y VLC
(si tu ffprobe la incluye). Hazlo antes de grabar: un minuto ahora puede salvar un disco.

* Después de una compilación: **Diagnosticar el disco**, que compara el disco con el proyecto.
* Para cualquier carpeta de disco o imagen ISO: **Archivo › Diagnosticar un disco**. Elige el disco con
  **Carpeta…** o **Imagen ISO…**; marca **Comparar con el proyecto abierto** para comprobarlo con el
  proyecto que tienes abierto. Después haz clic en **Diagnosticar**.

![El diagnóstico de un disco: lo que contiene, las comprobaciones de los jueces independientes y lo que hace libbluray con él](../../images/es/diagnosis.webp)

El informe dice lo que contiene el disco (títulos, menús, pistas), cada comprobación hecha y su resultado,
lo que ha encontrado libbluray, y lo que ninguna de estas comprobaciones puede demostrar: solo un
reproductor puede mostrar cómo se comporta un reproductor. Leer un disco lleno lleva unos minutos; puedes
detenerlo. Los nombres de las comprobaciones están en inglés, sea cual sea el idioma de BDStyler;
cada fallo va precedido de **Comprobación fallida**.

También puedes diagnosticar un disco después de grabarlo: elige la unidad de la grabadora (como `D:\`) con
**Carpeta…**.

## Probar el disco sin grabarlo

* **VLC** abre una carpeta de disco o una imagen ISO: una forma rápida de ver los vídeos, oír el sonido y
  ver los subtítulos. No es una prueba de los menús: VLC no maneja todos los tipos de menús Blu-ray.
* En Windows, un doble clic en una imagen ISO la abre como un disco en una unidad, para ver sus archivos.

Siguiente: [Grabar](10-burning.md).
