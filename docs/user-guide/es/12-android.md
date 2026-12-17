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
    menú principal.
  * **Títulos**: añade vídeos, elige el vídeo de un título, ajusta sus capítulos (también capítulos
    automáticos, o los del archivo), sus pistas de audio y sus subtítulos, y lo que ocurre al final. Bajo cada
    pista de subtítulos dibujada a partir de un texto (un archivo de subtítulos, una pista de texto del vídeo),
    **Color de las letras** y **Tamaño de las letras** le dan un aspecto propio en lugar del del disco (desde
    la 1.5.0); una pista de imágenes copiada conserva las imágenes que tiene, y una nota lo dice. **Desfase
    (ms)** mueve toda la pista en el tiempo, para cualquier pista que va al disco, también una copiada: un
    número positivo la retrasa, uno negativo la adelanta. El teclado numérico del teléfono no tiene signo
    menos, así que usa los botones **−** y **+**, que la mueven de 100 en 100 ms (un número negativo escrito
    en el ordenador se muestra y se conserva). **Subtítulos forzados (experimental)** marca la pista como
    forzada, para una pista que BDStyler dibuja o convierte (una pista PGS copiada conserva sus propios
    indicadores, y el interruptor está desactivado para ella); ningún reproductor se ha probado con ello, y no
    se sabe qué hace un reproductor con una pista forzada cuando los subtítulos están desactivados.
    **Mantener los estilos del archivo (experimental)** es para una pista de un archivo o de un flujo ASS o
    SSA: se dibuja con los colores y en los lugares que dice su guion, en lugar del aspecto del disco (el
    interruptor está desactivado para cualquier otra pista); ningún reproductor se ha probado con ello
    (consulta [Vídeos y títulos](05-videos-and-titles.md#subtítulos)). Bajo cada pista de audio,
    **Sonido en el disco** elige, como en el ordenador, entre **Convertido a AC-3 si hace falta** y
    **Sonido original (experimental)**, y dice en qué se convierte la pista en el disco (consulta [Vídeos y
    títulos](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original)).
  * **Disco**: el nombre del proyecto, la **Etiqueta del volumen** (el nombre del disco), el tipo de disco,
    la calidad del vídeo, el **Formato de vídeo** (1080, o 720p, experimental: probado solo en parte en un
    único reproductor, a 50 imágenes por segundo únicamente; elegirlo convierte los menús y cambia la velocidad de imagen, como en el ordenador), los
    fotogramas por segundo (la lista es la del formato), el tamaño, el color, el contorno y el margen de los
    subtítulos, y el fondo detrás de ellos (desde la 1.5.0, los tres últimos; el fondo es experimental y
    tiene su nota bajo su fila; en el teléfono no hay vista previa), la **Tasa
    de bits AC-3** (la tasa del sonido que se convierte a AC-3: [Crear el
    disco](09-making-the-disc.md#codificación)), **Normalizar el volumen** (desde la 1.3.0: todo sonido
    que se codifica se lleva a -23 LUFS, desactivado por defecto, con una nota bajo los ajustes que dice lo
    que hace), **Al iniciar el disco**, los colores del proyecto y **Comprobar**, que enumera los
    problemas. La fuente de los subtítulos elegida en un ordenador se conserva y se guarda, y una nota la
    muestra, pero no se puede cambiar aquí: el teléfono dibuja los subtítulos con Liberation Sans, y
    **Comprobar** lo dice cuando el proyecto nombra otra fuente.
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
simulación, tus propias plantillas y la grabación.

## El disco de prueba

**Compilar un disco de prueba** crea una película de 4 segundos con subtítulos y un menú, la compila y la
comprueba: una forma rápida de comprobar que BDStyler funciona en tu teléfono.

## Licencias

La pantalla **Licencias** muestra la licencia de cada componente que incluye la aplicación, ffmpeg
incluido.

Siguiente: [Glosario y preguntas](13-glossary-and-faq.md).
