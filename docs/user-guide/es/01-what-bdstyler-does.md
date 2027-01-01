# 1. Qué hace BDStyler

## Un disco con menús

Pon una película comprada en una tienda en un reproductor Blu-ray: aparece un **menú**, una imagen con
**botones** como «Reproducir», «Capítulos» o «Idiomas». Las flechas del mando a distancia mueven un
resaltado de un botón a otro, y **OK** (o **Intro**) hace lo que dice el botón resaltado: empezar la
película, mostrar otro menú, cambiar de idioma. Durante la película, la tecla **Top Menu** del mando
vuelve a mostrar el menú principal.

BDStyler crea discos así a partir de tus propios vídeos. Tú:

1. **añades tus vídeos**: cada uno se convierte en un **título** del disco (desde la 2.11.0, un título
   también puede ser un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental), experimental);
2. **diseñas los menús** con el ratón: un fondo, textos, imágenes, formas y botones, como en una
   diapositiva de una presentación;
3. **dices qué hace cada botón**: reproducir un título, reproducirlo desde un capítulo, mostrar otro
   menú, elegir un idioma o unos subtítulos;
4. **pruebas el disco en la pantalla**, con el teclado como mando a distancia;
5. dejas que BDStyler **cree el disco**: convierte los vídeos al formato Blu-ray, dibuja los menús,
   escribe los archivos del disco y los comprueba;
6. **lo grabas** en un Blu-ray virgen (o, desde la 2.6.0, en un DVD, como experimento) y lo ves en tu
   reproductor.

BDStyler hace todo esto en tu ordenador. Nunca envía nada por la red: tus vídeos y tus proyectos se
quedan contigo.

## Lo que necesitas

| Qué | Para qué | Notas |
|---|---|---|
| Un ordenador | para ejecutar BDStyler | Windows 10 u 11, macOS 13 o posterior, o Linux (Ubuntu 22.04 o Debian 12, o posteriores). Consulta [Instalar BDStyler](02-installing.md). |
| **ffmpeg** | el programa libre que BDStyler usa para leer y convertir vídeos | No viene con BDStyler: [instalarlo](02-installing.md#instalar-ffmpeg) lleva unos minutos. |
| Espacio en el disco duro | el disco se escribe en tu disco duro antes de grabarlo | La carpeta del disco y su imagen ISO ocupan cada una el tamaño del disco (hasta 25 GB para un BD-25), más algo de espacio durante el trabajo. La ventana **Compilar el disco** compara lo que puede necesitar el disco con el espacio libre. |
| Tus vídeos | el contenido del disco | Casi cualquier archivo de vídeo: MP4, MKV, MOV, AVI, M2TS, TS, WMV… Consulta [Vídeos y títulos](05-videos-and-titles.md). |
| Una **grabadora de Blu-ray** | para escribir el disco | Una unidad que graba Blu-ray; una grabadora de DVD no puede, aunque sí puede grabar un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental). Sirve una grabadora externa USB. |
| **Discos vírgenes** | los discos que grabas | **BD-R** (se graba una vez) o **BD-RE** (regrabable), o un DVD virgen para un disco en DVD. Consulta [qué disco comprar](10-burning.md#qué-disco-comprar). |
| Un reproductor Blu-ray | para ver el resultado | Un reproductor de salón o una videoconsola que lea Blu-ray. Un disco en DVD necesita además un reproductor que lea discos AVCHD; un reproductor de DVD no puede reproducirlo. |

Sin grabadora puedes igualmente diseñar el disco y crear su **imagen ISO** (un solo archivo que contiene
todo el disco): grábala más tarde, en otro ordenador o con otro programa.

## Lo que BDStyler no hace

* **DVD-Video y CD**: BDStyler no crea los DVD que leen los reproductores de DVD, y no graba CD. En un DVD
  solo puede poner un disco en alta definición, para un reproductor Blu-ray (AVCHD, experimental, desde la
  2.6.0: consulta [Discos AVCHD en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental)).
* **4K, HDR o 3D**: los discos son Full HD (1920 × 1080 píxeles), el formato Blu-ray más común, que
  cualquier reproductor Blu-ray lee. Un vídeo 4K se reduce a Full HD. Como **experimento**, un disco puede ser 720p
  (1280 × 720 píxeles), un formato que BDStyler escribe pero que **se ha probado solo en parte en un único reproductor**, a 50 imágenes
  por segundo: consulta [Crear el disco](09-making-the-disc.md#codificación).
* **Copiar discos comerciales**: BDStyler nunca lee un disco para copiarlo.
* **Editar vídeos**: no corta, acorta ni retoca ningún vídeo. Prepara primero tus vídeos en un programa
  de edición; BDStyler solo fija dónde están los **capítulos**.

## Las palabras que conviene conocer

Encontrarás estas palabras en BDStyler y en esta guía. El [glosario](13-glossary-and-faq.md#glosario)
las reúne todas.

* **Proyecto**: tu trabajo en BDStyler: la lista de vídeos, los menús, los ajustes. Se guarda en un
  archivo cuyo nombre termina en **.bdstyler**. El archivo del proyecto no contiene los vídeos: recuerda
  dónde están.
* **Título**: un vídeo del disco. Una película es un título; cada episodio de una serie es un título;
  cada extra es un título. Un pase de fotos es también un título.
* **Capítulo**: un punto de un título al que el espectador puede saltar, con las teclas **Siguiente** y
  **Anterior** del mando o con un botón de menú («Capítulo 3»).
* **Menú**: una pantalla del disco, con botones. Un disco puede tener varios menús: un **menú
  principal** (el que se muestra al iniciar el disco y con la tecla **Top Menu**), un menú de capítulos,
  un menú de idiomas…
* **Botón**: una parte de un menú que el espectador puede resaltar con las flechas y validar con **OK**.
  Un botón tiene una **acción**: lo que ocurre cuando se valida.
* **Pista de audio** y **pista de subtítulos**: un título puede llevar varias bandas sonoras (español,
  inglés…) y varios subtítulos. El espectador los elige con el mando o con botones de menú.
* **Plantilla**: un proyecto ya hecho: menús ya diseñados, con botones ya enlazados a títulos que esperan
  tus vídeos. BDStyler ofrece quince, cada una en tres combinaciones de colores.
* **Compilar**: crear el disco: convertir los vídeos, dibujar los menús y escribir los archivos del disco
  en tu disco duro. Lleva tiempo, tanto como duran los vídeos o más.
* **Carpeta del disco** e **imagen ISO**: lo que produce la compilación. La carpeta del disco contiene una
  carpeta **BDMV**: los archivos del Blu-ray, exactamente como estarán en el disco. La imagen ISO es lo
  mismo reunido en un solo archivo, listo para grabar.
* **Grabar**: escribir la imagen ISO, o la carpeta del disco, en uno o varios discos vírgenes con una
  grabadora, y comprobar cada uno.
* **BD-R**, **BD-RE**, **BD-25**, **BD-50**: los tipos de Blu-ray vírgenes: un BD-R se escribe una vez, un
  BD-RE se puede borrar y volver a escribir; un BD-25 contiene 25 GB (una capa), un BD-50 contiene 50 GB
  (dos capas).

Siguiente: [Instalar BDStyler](02-installing.md).
