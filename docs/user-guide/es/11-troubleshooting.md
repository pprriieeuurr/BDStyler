# 11. Cuando algo va mal

Busca tu problema más abajo. Si no está, o si la solución no ayuda, consulta
[Obtener ayuda](#obtener-ayuda) al final.

## Instalar e iniciar

### Windows no deja iniciar BDStyler

* «Windows protegió su PC»: haz clic en **Más información** y luego en **Ejecutar de todas formas**
  (consulta [Instalar BDStyler](02-installing.md#windows)).
* El Control inteligente de aplicaciones rechaza los programas sin firmar sin excepción: entonces
  BDStyler solo puede funcionar desde su código fuente.

### macOS dice «Apple no ha podido verificar…»

Abre **Ajustes del Sistema › Privacidad y seguridad** y haz clic en **Abrir igualmente** junto al mensaje
sobre BDStyler, una vez.

### No se encuentra ffmpeg, o no tiene libx264

Los vídeos muestran **? sin analizar** (un punto gris en el panel izquierdo) y la ventana **Compilar el
disco** dice que no se encuentra ffmpeg. Instala ffmpeg, indica luego su carpeta en **Archivo ›
Preferencias** y haz clic en **Comprobar**: las dos líneas deben empezar por ✓, y la de ffmpeg debe decir
**con libx264**. Consulta [Instalar ffmpeg](02-installing.md#instalar-ffmpeg). Después, selecciona cada
título y haz clic en **Volver a analizar** en la pestaña **Título**.

Antes de la versión 2.1.3 (y, en las series anteriores, antes de las versiones 2.0.5, 1.6.6, 1.5.7 y 1.4.11),
BDStyler no puede usar el ffmpeg de la mayoría de los sistemas Linux recientes,
aunque esté instalado (**✗ ffmpeg: ha fallado**, con el código 1 o 127).

### La interfaz está en otro idioma

**Archivo › Preferencias › Idioma de la interfaz** y vuelve a iniciar BDStyler.

### Ha desaparecido un panel

Haz clic en **Ver**, abajo en la ventana, y marca **Panel de menús y títulos**, **Panel de capas** o
**Panel de propiedades**.

## Vídeos y proyectos

### Un vídeo no está analizado

El título muestra **? sin analizar** (un punto gris): ffprobe no ha podido leer el archivo, o bien ffmpeg no
se encuentra o no se inicia. La barra de estado dijo por qué cuando se añadió el vídeo. Si ninguno de tus
vídeos está analizado, la causa suele ser ffmpeg: consulta [más
arriba](#no-se-encuentra-ffmpeg-o-no-tiene-libx264). Si los demás vídeos sí están analizados, comprueba que
este archivo se abre en un reproductor de vídeo como VLC. Si se abre, vuelve a guardarlo con un conversor de
vídeo (MP4 con vídeo H.264 es lo más seguro) y elige después el archivo convertido con **Sustituir el
vídeo…** (en la pestaña **Título**, o con clic derecho sobre el título). Si no se abre, el archivo está
dañado.

### Un vídeo no tiene pista de vídeo

El título muestra **✗ ninguna pista de vídeo** (un punto rojo): el archivo solo contiene sonido, o ninguna
imagen que BDStyler pueda usar. Elige otro archivo con **Sustituir el vídeo…**.

### Un vídeo está marcado con ↻ (por convertir)

Es normal (un punto ámbar en el panel izquierdo): el vídeo se convertirá al formato Blu-ray al crear el
disco. No hay nada que hacer.

### Faltan archivos al abrir un proyecto

Un proyecto recuerda dónde están sus vídeos, imágenes, subtítulos y música. Si los has movido o
renombrado, o has abierto el proyecto en otro ordenador, BDStyler los enumera en **Archivos no
encontrados** y ofrece **Buscar en una carpeta…**: elige la carpeta donde están ahora, y BDStyler los
encuentra por su nombre. Guarda tus archivos en la carpeta del proyecto (o en carpetas dentro de ella)
para moverlo todo junto.

### Los movimientos se ven entrecortados en el disco

Un vídeo grabado a 25, 30, 50 o 60 imágenes por segundo se convierte a la velocidad de imagen del disco
(23,976 salvo que hayas elegido otra), lo que repite o salta imágenes. Las comprobaciones de la ventana
**Compilar el disco** lo indican para cada título, con cuántas imágenes se pierden. En un disco a 23,976, un
vídeo a 25 imágenes por segundo pierde una imagen por segundo y uno a 30 pierde seis; un vídeo a 59,94 o
60 en un disco a 25 pierde imágenes de forma desigual, lo que se nota como un tirón en un barrido. Un
vídeo a 24 en un disco a 23,976, o a 30 en un disco a 29,97, pierde una imagen cada 40 segundos más o
menos, algo que nadie ve. Si la mayoría de tus vídeos están a 25 o 30 imágenes por segundo, abre esa
ventana y elige **Fotogramas** 25 o 29,97 (la ventana sugiere la velocidad que conviene a tus vídeos):
así se reproducen como se grabaron. Consulta [Crear el disco](09-making-the-disc.md#codificación) y
[Vídeos y títulos](05-videos-and-titles.md#conviene-saber).

## Crear el disco

### El botón Compilar sigue gris

Una línea marcada con ✗ en las **Comprobaciones** bloquea el disco: léela y corrige lo que dice. Las más
frecuentes se enumeran en [Crear el disco](09-making-the-disc.md#las-comprobaciones).

### El disco es demasiado grande

Las comprobaciones, o el final de la compilación, dicen que el disco ocupa más de lo que cabe en el disco
elegido.

* Elige **BD-50** en **Disco**, si tienes discos de 50 GB (para un disco en DVD, **DVD-9 AVCHD**, si tienes
  discos DVD+R DL).
* O elige **Vídeo: Ajustado al disco**: la calidad se adapta para llenar el disco, sin pasarse.
* O quita un título, o reparte los títulos en dos discos (dos proyectos).
* Los menús con música o con un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) también ocupan espacio: elige una
  [**Duración del menú**](06-menus.md#la-duración-de-un-menú) más corta, o un fondo fijo en lugar de un vídeo.

### No hay suficiente espacio libre

La carpeta del disco y la imagen ISO ocupan cada una el tamaño del disco, más el espacio que BDStyler
necesita mientras trabaja. Libera espacio en tu disco duro, o elige una **Carpeta del disco** y una
**Imagen ISO** en otro disco.

### La compilación ha fallado

El registro de la ventana dice qué ha fallado. Las causas habituales: el disco duro está lleno, un
archivo de vídeo se ha movido o está en un disco que se ha desconectado, o ffmpeg se ha detenido en un
archivo dañado. Corrige la causa y vuelve a compilar. Si no, guarda el registro y
[pide ayuda](#obtener-ayuda).

## Grabar

### No se encuentra la grabadora

* Comprueba que está conectada y encendida (algunas grabadoras USB necesitan su fuente de alimentación) y
  haz clic en **Actualizar**.
* Cierra los demás programas que puedan estar usándola (un reproductor, otro programa de grabación).
* En Windows, comprueba que la grabadora aparece en el Explorador de archivos.

### La grabadora rechaza el disco

La línea **Disco** de la ventana **Grabar el disco** dice por qué:

* **El disco de la grabadora ya está grabado: hace falta un disco virgen o regrabable.**, o **El BD-R de la
  grabadora ya se ha grabado: hace falta un disco virgen o regrabable.** (la clase de disco puede ser otra):
  pon un disco virgen, o uno regrabable (BD-RE, DVD±RW), que BDStyler borra después de preguntarte.
* **El disco de la grabadora es un DVD-R DL, que BDStyler no graba: usa un DVD+R DL.**
* **El disco de la grabadora es un CD-R: BDStyler graba BD-R, BD-RE, DVD±R y DVD±RW.** (u otra clase de
  disco): pon uno de esos.
* **El disco de la grabadora no es ni un BD ni un DVD grabable.**
* **Esta grabadora no graba discos Blu-ray: necesita un DVD virgen o regrabable.**: una grabadora de DVD
  solo graba un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental). Usa una grabadora de
  Blu-ray para un disco Blu-ray.
* **Esta unidad no graba discos Blu-ray ni DVD.**: usa otra unidad.
* **La imagen (…) no cabe en el disco (…).**: pon un disco más grande (la imagen de un DVD-9 necesita un
  DVD+R DL), o crea una más pequeña.

### La grabación ha fallado

* Prueba con otro disco, mejor de otra marca. Apunta el mensaje del registro.
* Deja la velocidad en **Automática** (2× como mucho en un disco Blu-ray, 4× en un DVD).
* Conecta la grabadora directamente al ordenador, con su fuente de alimentación.
* Un disco de una sola grabación (BD-R, DVD±R) cuya escritura había empezado se pierde; uno regrabable
  (BD-RE, DVD±RW) se puede volver a grabar. El mensaje dice cuál es el caso: **El disco se puede volver a
  grabar.**, **El disco es inutilizable.** o **No se ha tocado el disco.**; en un DVD-R, también puede
  aparecer **La pista estaba reservada: puede que el disco ya no sirva.**
* Prueba **Herramienta del sistema…**, u otro programa de grabación, con la misma imagen ISO: si también
  falla, la causa es el disco o la grabadora.

### «El disco está grabado, pero … no se ha comprobado»

La grabadora no ha vuelto a leer el disco después de la grabación. Saca el disco, vuelve a ponerlo y haz
clic en **Comprobar un disco** en la ventana **Grabar el disco** (con la imagen ISO que se grabó): eso
dice si el disco está bien ([Comprobar un disco](10-burning.md#comprobar-un-disco)).

### «El disco de la grabadora no se ha cambiado»

Al grabar varias copias, BDStyler espera un disco que no sea el que acaba de grabar ([Cómo sabe BDStyler
que has cambiado el disco](10-burning.md#cómo-sabe-bdstyler-que-has-cambiado-el-disco)). Abre la bandeja,
saca el disco grabado, pon el siguiente y cierra la bandeja.

## Reproducir el disco

### El reproductor no lee el disco en absoluto

* Comprueba el disco: **Archivo › Diagnosticar un disco**, eligiendo la unidad de la grabadora con
  **Carpeta…**.
* Prueba el disco en otro reproductor, o en un ordenador.
* Algunos reproductores no leen los BD-R «LTH», o los BD-RE: prueba con un BD-R normal.
* Un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental) necesita un reproductor Blu-ray
  que lea discos AVCHD; un reproductor de DVD no puede reproducirlo, y todavía no se ha probado ningún
  reproductor con un disco así. La imagen de un disco Blu-ray grabada en un DVD no es un disco AVCHD:
  compila un proyecto cuyo disco sea un DVD-5 o un DVD-9.
* Limpia el disco y comprueba que el reproductor está actualizado (su fabricante ofrece actualizaciones).

### El menú aparece sin botones

Los discos creados por BDStyler antes de la versión 0.11.0 no dibujaban botones en algunos reproductores:
vuelve a compilar el proyecto con una versión actual. Si un disco creado con BDStyler 1.0 o posterior hace
esto, por favor, comunícalo.

### Suena el idioma o salen los subtítulos equivocados

Un botón de menú elige una pista por su **número**, salvo que esté configurado para elegir [por el
idioma](07-buttons.md#elegir-por-el-idioma). Con un número, comprueba en la pestaña **Título** de cada título que
las pistas están en el mismo orden en todos ([más](07-buttons.md#el-idioma-elegido-se-recuerda)). Con un
idioma, cada título reproduce su primera pista en ese idioma: comprueba el idioma y el orden de sus pistas.

### La tecla Pop-up no hace nada

Los menús emergentes son experimentales. Lo que hay que comprobar está en las
[preguntas](13-glossary-and-faq.md#la-tecla-pop-up-no-hace-nada-en-mi-reproductor).

### La pantalla se pone negra cuando la música de un menú vuelve a empezar

La música de los menús es experimental (consulta [Los menús](06-menus.md#la-música)). Quita la música del
menú si tu reproductor hace esto, y comunícalo. Un menú con música, o con un vídeo de fondo, vuelve a empezar
cuando termina su clip: una [**Duración del menú**](06-menus.md#la-duración-de-un-menú) más larga, como
**Automática (≥ 5 min)**, hace que eso ocurra menos a menudo.

## Cuando BDStyler se detiene

### BDStyler se ha cerrado de repente, o el ordenador se ha apagado

Vuelve a iniciar BDStyler. Si un proyecto tenía cambios sin guardar, BDStyler ofrece la copia que había
guardado aparte (**Recuperación de proyectos**):

* **Recuperar** vuelve a abrir el proyecto como estaba, marcado como modificado, sin tocar su archivo:
  guárdalo para conservarlo.
* **Eliminar la copia** renuncia a ella.
* **Más tarde** vuelve a preguntar en el próximo inicio.

### «Error inesperado»

Una ventana te dice que algo ha ido mal dentro de BDStyler. Normalmente puedes seguir trabajando; guarda
tu proyecto con otro nombre por si acaso. **Copiar los detalles** pone los detalles técnicos en el
portapapeles, para un informe; **Informar del problema…** abre la página donde se informa de los
problemas; **Abrir la carpeta del registro** muestra el registro.

## Obtener ayuda

**Archivo › Ayuda** muestra la versión de BDStyler y reúne:

* **Documentación en línea** (**F1**, o **Cmd+?** en un Mac): esta guía en el
  [sitio web de BDStyler](https://pprriieeuurr.github.io/BDStyler/es/docs/), con un buscador, en el idioma de
  la interfaz. Hasta la versión 2.1.1 se abre en su lugar la página de BDStyler en GitHub, que también lleva
  a esta guía.
* **Última versión en línea**: la página de la versión más reciente. Compárala con la tuya: puede que tu
  problema ya esté resuelto.
* **Informar de un problema…**: la página donde se informa de los problemas, con un formulario que
  rellenar. Hace falta una cuenta gratuita de GitHub.
* **Abrir la carpeta del registro**: la carpeta del registro, `bdstyler.log` (lo que ha hecho BDStyler: los
  proyectos abiertos y guardados, los pasos de cada compilación, cada error inesperado) y `crash.log` (lo
  que se pudo decir cuando BDStyler se detuvo del todo).

Un informe útil dice:

1. lo que hiciste, lo que esperabas y lo que pasó en su lugar;
2. la versión de BDStyler (**Archivo › Ayuda**) y tu sistema;
3. para un disco que un reproductor rechaza: la marca y el modelo del reproductor, y lo que dice
   **Archivo › Diagnosticar un disco** del disco;
4. el registro, si ayuda.

Los informes se escriben en inglés, pero un informe en español es mejor que ningún informe.

> [!NOTE]
> El registro se queda en tu ordenador: BDStyler nunca envía nada. Contiene los nombres de tus archivos y
> carpetas: léelo antes de adjuntarlo a un informe.

Siguiente: [BDStyler en Android](12-android.md).
