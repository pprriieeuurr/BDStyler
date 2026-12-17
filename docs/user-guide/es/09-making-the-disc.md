# 9. Crear el disco

**Compilar** convierte el proyecto en un disco de verdad, en tu disco duro: los vídeos se convierten al
formato Blu-ray, se dibujan los menús y los subtítulos, y se escriben los archivos del disco, que después
se reúnen en una imagen ISO lista para grabar. Todavía no se graba nada.

Abre la ventana **Compilar el disco** con **Inicio › Compilar**, **Disco › Compilar** o
**Ctrl+Mayús+B**. Guarda antes tu proyecto: BDStyler guarda una copia de tus cambios antes de compilar,
pero un proyecto guardado es más seguro.

![La ventana Compilar el disco una vez escrito el disco: las comprobaciones, el registro y los botones que abren la carpeta, diagnostican o graban el disco](../../images/compile-dialog.png)

## Salida

* **Carpeta del disco**: la carpeta donde se escribe el disco. Debe estar vacía o no existir todavía;
  BDStyler propone un nombre libre junto al proyecto. Contendrá dos carpetas, `BDMV` y `CERTIFICATE`: el
  disco, exactamente como se grabará.
* **Crear también una imagen ISO (UDF 2.50, releída y verificada)**: el disco reunido en un solo archivo
  `.iso`, el que se graba. Déjala marcada. Una vez hecha la imagen, BDStyler la vuelve a leer para
  comprobarla. También es lo que permite comprobar más tarde un disco grabado ([Comprobar un
  disco](10-burning.md#comprobar-un-disco)).
* **Imagen ISO**: dónde va la imagen, propuesta junto al proyecto.
* **Grabar el disco al final de la compilación**: márcala para grabar sin esperar, si ya hay un disco
  virgen en la grabadora (consulta [Grabar](10-burning.md)).

## Codificación

Estos ajustes se guardan con el proyecto.

* **Disco**: **BD-25 (25 GB, una capa)** o **BD-50 (50 GB, dos capas)**: el disco virgen que vas a
  grabar. BDStyler comprueba que el disco puede contenerlo todo.
* **Vídeo**: cómo se convierten los vídeos.
  * **Calidad estándar (CRF 19)**: una calidad constante, muy buena, con los ajustes Blu-ray de x264. El
    tamaño depende de los vídeos. Casi siempre la opción correcta.
  * **Alta calidad (CRF 17)**: una imagen todavía más fiel, y archivos más grandes.
  * **Ajustado al disco**: BDStyler calcula la calidad que llena el disco elegido, sin pasarse. Útil
    cuando los vídeos son largos: tres horas de vídeo en un BD-25, por ejemplo. Las comprobaciones te
    avisan si la calidad se volviera demasiado baja para la alta definición.
* **Subtítulos**: el tamaño (**Pequeños**, **Normales**, **Grandes**) y el color (**Blancos**,
  **Amarillos**) de todos los subtítulos dibujados a partir de texto. Los subtítulos copiados de un vídeo
  Blu-ray conservan su propio aspecto.
* **Modo borrador: codificación rápida, NO conforme (para pruebas)**: convierte mucho más rápido, pero sin
  seguir las reglas del Blu-ray. Útil para comprobar un proyecto rápidamente en un ordenador; **no grabes
  nunca un borrador**: BDStyler no lo ofrece para grabar.

No hace falta abrir esta ventana para ver lo que los ajustes **Disco** y **Vídeo** hacen con el tamaño,
ni para cambiarlos: el **medidor de tamaño** de la ventana principal muestra, mientras editas, lo máximo
que puede ocupar el disco, y su menú elige el disco y la calidad del vídeo, en los mismos ajustes del
proyecto. Cuenta cada vídeo a su velocidad más alta, así que es un máximo, nunca una promesa, y se vuelve
ámbar a partir del 90 % del disco ([El medidor de tamaño](04-the-window.md#el-medidor-de-tamaño)). Está
atenuado mientras esta ventana está abierta.

## Las comprobaciones

Antes de que hagas clic en **Compilar**, la lista **Comprobaciones** dice lo que BDStyler ha encontrado,
línea por línea:

* **✗**, en rojo: un **error**. El disco no se puede crear hasta que lo corrijas. La línea dice qué y
  dónde.
* **⚠**: un **aviso**. El disco se puede crear, pero algo no será como quizá esperas: un vídeo cuyos
  fotogramas por segundo se convierten, una pista de sonido que pierde calidad, un botón oculto, un menú
  con música (experimental), un tamaño por encima del 90 % del disco elegido (todavía no se ha grabado
  ningún disco lleno casi hasta su capacidad)…
* **✓**: una buena noticia, como que el tamaño cabe en el disco elegido con espacio de sobra.

La lista también dice cómo se convertirán los vídeos y cuánto espacio puede ocupar el disco, comparado
con el espacio libre de tu disco duro.

Los errores que más probablemente encontrarás, y qué hacer:

| Error | Qué hacer |
|---|---|
| Un título no tiene vídeo | llena el hueco, o **Títulos › Quitar los huecos vacíos** |
| Un menú no tiene ningún botón | añade un botón: un menú de disco necesita al menos uno |
| Un elemento se sale del marco del menú | vuelve a meterlo en el marco de 1920 × 1080 |
| Un menú es de 1280 × 720 | pon su **Resolución** en 1920 × 1080 |
| Falta un archivo (vídeo, subtítulos, música) | vuelve a ponerlo en su sitio, o elígelo de nuevo |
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
  un ordenador modesto o en alta calidad.
* Puedes seguir haciendo otras cosas. BDStyler se niega a cerrarse mientras compila.
* **Cancelar la compilación** se detiene enseguida y borra lo que se ha escrito. Cerrar la ventana pide
  confirmación antes.

Al final, la ventana indica **Terminado.** y compara el tamaño real del disco con el disco elegido: si un
disco es demasiado grande para un BD-25, se indica, con el consejo de grabarlo en un BD-50.

* **Abrir la carpeta** muestra la carpeta del disco.
* **Diagnosticar el disco** lo comprueba (ver más abajo).
* **Grabar el disco…** graba la imagen ISO (consulta [Grabar](10-burning.md)), en tantos discos como
  pidas ([Grabar varias copias](10-burning.md#grabar-varias-copias)). Sin imagen ISO, graba en su lugar la
  carpeta del disco, mediante una imagen temporal que BDStyler escribe primero y borra después
  ([Grabar una carpeta](10-burning.md#grabar-una-carpeta)).

Si algo falla, la ventana indica **Error.** y el motivo, en el registro; no se conserva nada escrito a
medias. Si solo ha fallado la imagen ISO, se conserva la carpeta del disco.

## Comprobar el disco

El **diagnóstico** vuelve a leer un disco terminado con comprobaciones propias, que no dependen del código
que lo escribió, y después lo abre con **libbluray**, la biblioteca que usan muchos reproductores y VLC
(si tu ffprobe la incluye). Hazlo antes de grabar: un minuto ahora puede salvar un disco.

* Después de una compilación: **Diagnosticar el disco**, que compara el disco con el proyecto.
* Para cualquier carpeta de disco o imagen ISO: **Disco › Diagnosticar** (o **Archivo › Diagnosticar un
  disco**). Elige el disco con **Carpeta…** o **Imagen ISO…**; marca **Comparar con el proyecto abierto**
  para comprobarlo con el proyecto que tienes abierto. Después haz clic en **Diagnosticar**.

![El diagnóstico de un disco: lo que contiene, las comprobaciones de los jueces independientes y lo que hace libbluray con él](../../images/diagnosis.png)

El informe dice lo que contiene el disco (títulos, menús, pistas), cada comprobación hecha y su resultado,
lo que ha encontrado libbluray, y lo que ninguna de estas comprobaciones puede demostrar: solo un
reproductor puede mostrar cómo se comporta un reproductor. Leer un disco lleno lleva unos minutos; puedes
detenerlo.

También puedes diagnosticar un disco después de grabarlo: elige la unidad de la grabadora (como `D:\`) con
**Carpeta…**.

## Probar el disco sin grabarlo

* **VLC** abre una carpeta de disco o una imagen ISO: una forma rápida de ver los vídeos, oír el sonido y
  ver los subtítulos. No es una prueba de los menús: VLC no maneja todos los tipos de menús Blu-ray.
* En Windows, un doble clic en una imagen ISO la abre como un disco en una unidad, para ver sus archivos.

Siguiente: [Grabar](10-burning.md).
