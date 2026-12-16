# 12. BDStyler en Android

BDStyler también funciona en teléfonos y tabletas Android (Android 8 o posterior, procesador Arm de 64
bits, que tienen casi todos los teléfonos recientes). Crea el disco en el teléfono; después grabas su
imagen ISO en un ordenador, porque los teléfonos no tienen grabadora de Blu-ray.

> [!WARNING]
> El disco rápido se ha probado en un teléfono. El **editor de proyectos** todavía no se ha usado nunca en
> un teléfono: guarda una copia de un proyecto antes de sobrescribirlo en el teléfono y, por favor,
> comunica lo que vaya mal.

## Instalar

1. En el teléfono, abre la [última versión](https://github.com/pprriieeuurr/BDStyler/releases/latest) y
   descarga `BDStyler-<version>-android-arm64.apk`.
2. Abre el archivo descargado. Android pide, una vez, permitir que tu navegador (o tu gestor de archivos)
   instale aplicaciones desconocidas: permítelo y luego instala.

BDStyler no viene de Google Play, pero está firmado con la clave del proyecto: cada versión nueva se
instala encima de la anterior y conserva tus datos.

## Un disco de tus vídeos, rápido

La parte **Disco de vídeos** de la aplicación crea un disco con unos pocos toques:

1. **Elegir vídeos**: hasta ocho vídeos del teléfono, y luego **Aceptar**.
2. **Plantilla**: el aspecto del menú, como en un ordenador.
3. **Preparar el disco**: el teléfono analiza los vídeos y luego muestra los fotogramas por segundo del
   disco y su tamaño máximo. Si al teléfono le falta espacio, lo dice.
4. Cambia el **Nombre del disco** y los **Textos de los menús** (cada botón y cada texto).
5. **Compilar el disco**. El **Modo borrador** crea un disco rápido, no conforme, solo para probar; déjalo
   desactivado para un disco que vayas a grabar.

La compilación continúa con la pantalla apagada y mientras usas otras aplicaciones; una notificación
muestra su avance. Tarda más o menos lo que duran los vídeos, a menudo más: deja el teléfono enchufado.
Al final, el teléfono comprueba el disco con las mismas comprobaciones que **Diagnosticar un disco** en
un ordenador, y la imagen ISO está en la carpeta `Download/BDStyler` del teléfono («Descargas» en algunas
aplicaciones).

Para grabarla: copia la imagen a un ordenador (con un cable USB, una tarjeta de memoria o una carpeta en
la nube) y luego, en BDStyler en el ordenador, **Archivo › Grabar una imagen ISO** (consulta
[Grabar](10-burning.md)).

## Editar un proyecto

La parte **Proyectos** abre los mismos proyectos `.bdstyler` que el ordenador, o crea otros nuevos:

* **Abrir un proyecto…** abre un proyecto copiado en el teléfono; **Nuevo proyecto…** crea uno a partir
  de una plantilla; **Recuperar** devuelve los cambios que no se habían guardado.
* Tres pestañas: **Menús**, **Títulos** y **Disco**.
  * **Menús**: toca un elemento para seleccionarlo, arrástralo para moverlo, arrastra su esquina para
    cambiar su tamaño. Añade textos, imágenes, formas y botones; ajusta sus colores, las acciones de los
    botones y su navegación; el fondo y la música del menú; añade, duplica o elimina menús, y elige el
    menú principal. Los efectos de un texto, de una imagen y de una forma también se ajustan aquí, con
    los mismos campos y los mismos límites que en un ordenador: **Contorno**, **Sombra**, **Opacidad**,
    **Rotación** y **Degradado** (consulta [Los menús](06-menus.md#los-textos)). El menú se dibuja con
    ellos. Los botones **−** y **+** de un ángulo dan la vuelta: de 345 a 0, y de 0 a 345. Los dos
    desplazamientos de una sombra pueden ser negativos: por eso sus campos abren el teclado de letras,
    donde el signo menos está entre los símbolos (el teclado numérico de algunos teléfonos no lo tiene);
    el botón **−** también baja de cero. **X** e **Y** también abren el teclado de letras mientras el
    elemento empieza antes del menú, algo que puede hacer una forma girada un cuarto de vuelta. Los campos
    de **Posición y tamaño** aceptan lo que muestran, incluso más allá del menú: un elemento que empieza
    por encima del menú, o que es más alto que él, conserva su número, y **+** y **−** lo cambian a partir
    de ahí: tras un paso de uno de ellos, el otro lo devuelve, salvo que ese paso se haya quedado corto en
    un extremo (en 0, en 1 para un tamaño, o en el borde derecho o inferior del menú): el otro botón da
    entonces un paso entero, y el número no es el de antes. Un botón puede no hacer nada, o menos que un
    paso, cuando el elemento llega al borde derecho o inferior del menú, termina unos píxeles antes, lo
    sobrepasa o es más largo que él, y cuando el elemento fue cambiado por algo distinto de ese campo, por
    ejemplo al arrastrarlo. Si tocas el número o deshaces un cambio, esos límites se toman de nuevo desde
    donde está el elemento entonces.
  * **Títulos**: añade vídeos, elige el vídeo de un título, ajusta sus capítulos (también capítulos
    automáticos, o los del archivo), sus pistas de audio y sus subtítulos, y lo que ocurre al final. Bajo cada pista de audio,
    **Sonido en el disco** elige, como en el ordenador, entre **Convertido a AC-3 si hace falta** y
    **Sonido original (experimental)**, y dice en qué se convierte la pista en el disco (consulta [Vídeos y
    títulos](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original)).
  * **Disco**: el nombre del proyecto, la **Etiqueta del volumen** (el nombre del disco), el tipo de disco,
    la calidad del vídeo, el **Formato de vídeo** (1080, o 720p, experimental: probado solo en parte en un
    único reproductor, a 50 imágenes por segundo únicamente; elegirlo convierte los menús y cambia la velocidad de imagen, como en el ordenador), los
    fotogramas por segundo (la lista es la del formato), el tamaño y el color de los subtítulos, la **Tasa
    de bits AC-3** (la tasa del sonido que se convierte a AC-3: [Crear el
    disco](09-making-the-disc.md#codificación)), **Normalizar el volumen** (desde la 1.3.0: todo sonido
    que se codifica se lleva a -23 LUFS, desactivado por defecto, con una nota bajo los ajustes que dice lo
    que hace), **Al iniciar el disco**, los colores del proyecto y **Comprobar**, que enumera los
    problemas.
* **Deshacer** y **Rehacer**, **Guardar** y **Guardar como…**.

Cuando compilas un proyecto en el teléfono, se compila con los ajustes que contiene, **Normalizar el
volumen** incluido: el teléfono mide entonces cada sonido con su propio ffmpeg, y una pista AC-3 que se
copiaría se codifica de nuevo, lo que dice **Sonido en el disco**. El nivel se verificó con una medición
por software en un ordenador (consulta [Crear el disco](09-making-the-disc.md#codificación)); **la
medición todavía no se ha probado en un teléfono**, y la compilación tarda más con ella.

Un proyecto guardado en el teléfono conserva las rutas que usa el ordenador. Si un vídeo o una imagen del
proyecto no está en el teléfono, la aplicación lo enumera en **Archivos no encontrados**: cópialos al
teléfono y luego **Buscarlos en este teléfono**; se encuentran por su nombre.

Lo que el teléfono no hace: seleccionar varios elementos a la vez, copiar y pegar de un menú a otro, la
simulación, tus propias plantillas y la grabación. Una forma girada con otro ángulo que un cuarto de
vuelta se dibuja girada, pero el marco que la rodea, el que arrastras y cambias de tamaño, es el de su
caja antes de girar.

## El disco de prueba

**Compilar un disco de prueba** crea una película de 4 segundos con subtítulos y un menú, la compila y la
comprueba: una forma rápida de comprobar que BDStyler funciona en tu teléfono.

## Licencias

La pantalla **Licencias** muestra la licencia de cada componente que incluye la aplicación, ffmpeg
incluido.

Siguiente: [Glosario y preguntas](13-glossary-and-faq.md).
