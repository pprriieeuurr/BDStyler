# 4. La ventana

![La ventana de BDStyler: la barra de título y la barra de herramientas arriba, los menús, los títulos y las capas a la izquierda, un menú en edición en el centro y las propiedades del botón seleccionado a la derecha](../../images/es/main-window.webp)

BDStyler tiene una sola ventana, la misma en Windows, Linux y macOS (novedad de la versión 2.0, que
sustituye a las dos interfaces de la versión 1). De arriba abajo y de izquierda a derecha, contiene:

1. la **barra de título**: el nombre del proyecto y si está guardado, el botón **Archivo**, guardar,
   deshacer y rehacer, el conmutador **Edición** / **Simulación** y el cuadro de **búsqueda de comandos**;
2. la **barra de herramientas**: añadir elementos, vídeos y menús, organizar la selección, ver hasta qué
   punto puede llenarse el disco, compilar y grabar;
3. el **panel de menús y títulos**, a la izquierda: los menús en imágenes, los títulos y la **lista de
   capas** del menú abierto;
4. el **editor**, en el centro: el menú en el que trabajas, tal como lo mostrará el televisor;
5. el **panel Propiedades**, a la derecha, con sus cuatro pestañas: **Propiedades**, **Título**,
   **Navegación** y **Estilo**;
6. la **barra de estado**, abajo: qué hacer a continuación, el botón **Ver** y el zoom.

Los proyectos, las plantillas y los discos tienen además una vista propia que ocupa toda la ventana: la
[vista Archivo](#la-vista-archivo).

## La barra de título

* El nombre del proyecto y, debajo, **Guardado**, **Cambios sin guardar** o **Aún sin guardar**. En
  una ventana estrecha no cabe esa línea: queda la marca **Modificado** mientras haya cambios sin
  guardar.
* **Archivo** abre la [vista Archivo](#la-vista-archivo).
* **Guardar** (el icono del disquete, **Ctrl+S**), **Deshacer** (**Ctrl+Z**) y **Rehacer** (**Ctrl+Y**;
  **Ctrl+Mayús+Z** en Linux y en un Mac).
* **Edición** y **Simulación**: probar el disco en la pantalla y volver a editar (**F5**; consulta
  [Probar el disco](08-trying-the-disc.md)).
* **Buscar un comando** (**Alt+Q**, **⌥Q** en un Mac): escribe unas letras de lo que quieres hacer («grabar»,
  «paleta», «cuadrícula») y pulsa **Intro**. Así se encuentran casi todos los comandos de BDStyler, y la
  lista muestra los atajos de teclado.

En Windows, BDStyler dibuja él mismo esta barra, con los botones que minimizan, maximizan y cierran la
ventana: arrastra la ventana por una parte vacía de la barra. Si prefieres la barra de título de Windows,
marca **Usar la barra de título del sistema** en **Archivo › Preferencias** y vuelve a iniciar BDStyler. En
Linux y macOS, la barra de título del sistema está encima de esta. Donde el sistema dibuja su barra de título
(en Linux y macOS, o en Windows con esa casilla marcada), muestra el nombre del proyecto (y el icono, salvo
en un Mac), y la barra de BDStyler no los repite. En un Mac, los comandos están además en la barra de menús, en la parte
superior de la pantalla.

## La barra de herramientas

| Grupo | Comandos |
|---|---|
| **Añadir** | **Texto**, **Imagen**, **Forma** (elige una en la lista), **Botón** |
| **Medios y menús** | **Añadir vídeos**, **Nuevo menú** |
| **Organizar** | **Alinear** (una lista para alinear o distribuir por igual), **Al frente**, **Al fondo**, **Adelante**, **Atrás** (el [apilamiento](06-menus.md#apilar) de los elementos), **Agrupar**, **Desagrupar** |

A la derecha están el [medidor de tamaño](#el-medidor-de-tamaño), **Compilar** (**Ctrl+Mayús+B**) y
**Grabar**, que permite grabar una imagen ISO o una carpeta de disco ([Grabar](10-burning.md)). Pasa el
ratón por un botón para leer su nombre y su atajo de teclado. En una ventana estrecha, los botones conservan
solo su icono y los comandos de **Organizar** se reúnen en un solo botón; el medidor se queda.

## El panel de menús y títulos

El panel de la izquierda tiene tres partes, una debajo de otra; arrastra la línea que separa dos de ellas
para dar más sitio a una.

* **Menús**: cada menú en una pequeña imagen numerada; el menú principal lleva una ★ en la esquina de su imagen.
  Haz clic en uno para abrirlo en el editor; el botón **+**, o la tarjeta **Nuevo menú**, añaden otro.
  Arrastra uno a otro sitio para [cambiar el orden de los menús](06-menus.md#gestionar-los-menús). Haz clic
  derecho en un menú para abrirlo, renombrarlo, duplicarlo, moverlo o eliminarlo, o para establecerlo como
  menú principal.
* **Títulos y vídeos**: una línea por título, con un punto de color (explicado en
  [Vídeos y títulos](05-videos-and-titles.md#el-análisis-de-un-vídeo)), unas palabras cuando su vídeo
  se va a convertir, se copia a la fuerza o no se puede usar, su duración y su número de capítulos; el
  título que inicia el disco dice además **inicia el disco**
  ([Reproducción](05-videos-and-titles.md#reproducción)), y el que tiene un
  [menú emergente](05-videos-and-titles.md#menú-emergente) dice **menú emergente**, con un pequeño signo de
  menú al final de la línea; un hueco sin vídeo pone **(por elegir)**, y un título que muestra fotos dice
  **pase de fotos**. Una línea demasiado estrecha para todas
  sus palabras deja fuera las que ya dicen los signos del final o la forma de su punto. Haz clic en un título para ver la pestaña **Título** a la derecha; haz doble clic en un
  hueco para elegir su vídeo; haz clic derecho en un título para ver sus comandos (elegir su vídeo, o fotos en el caso
  de un hueco, volver a analizarlo, renombrarlo, eliminarlo, reproducirlo al iniciar el disco, crear, editar o
  quitar su menú emergente). Encima de la lista, un botón añade vídeos y otro
  [un hueco vacío](05-videos-and-titles.md#añadir-un-hueco-vacío); un clic derecho en el encabezado de la
  lista añade un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) (experimental).
* **Capas**: una fila por cada elemento del menú abierto, el que está delante arriba, con un ojo para
  ocultarlo y un candado para protegerlo, y después una fila para el **Fondo** del menú. El botón del embudo
  filtra las filas. La [sección Capas de Los menús](06-menus.md#capas) lo cuenta todo.

El botón **Ver** de la barra de estado muestra u oculta el panel entero (**Panel de menús y títulos**) o
solo las capas (**Panel de capas**).

## El editor

El menú se muestra al tamaño de un menú Blu-ray, 1920 × 1080 píxeles (1280 × 720 en un disco 720p, un
formato experimental), reducido o ampliado para caber en la ventana: el zoom cambia la vista, nunca el menú.
Haz clic en un elemento para seleccionarlo; **Ctrl**+clic o **Mayús**+clic selecciona varios; arrastra desde
una parte vacía del menú, o desde un elemento bloqueado, para seleccionar los elementos que queden en un
rectángulo. Un clic derecho abre los comandos que se aplican a lo que hay bajo el ratón.
[Los menús](06-menus.md) explican todo lo que puedes hacer aquí. También puedes arrastrar archivos desde tu
gestor de archivos a la ventana: los vídeos se convierten en títulos, y una imagen soltada sobre el menú pasa
a ser una imagen del menú.

## El panel Propiedades

El panel de la derecha muestra aquello en lo que estás trabajando, en cuatro pestañas:

* **Propiedades**: el elemento seleccionado (su texto o su etiqueta, su posición y su tamaño, lo que hace un
  botón); con varios elementos seleccionados, la
  [posición y el tamaño de la selección](06-menus.md#cambiar-el-tamaño-de-varios-elementos-a-la-vez); sin nada
  seleccionado, el propio menú: su nombre, su fondo y su música, y una breve sección **Información**.
* **Título**: el título seleccionado en el panel izquierdo ([Vídeos y
  títulos](05-videos-and-titles.md#la-pestaña-título)).
* **Navegación**: adónde llevan las flechas del mando desde el botón seleccionado
  ([Los botones](07-buttons.md#pasar-de-un-botón-a-otro-la-navegación)).
* **Estilo**: las fuentes, los colores y los contornos, y el aspecto de un botón; con varios elementos
  seleccionados, [los de todos a la vez](06-menus.md#el-estilo-de-varios-elementos-a-la-vez); sin nada
  seleccionado, los colores del proyecto.

Cada pestaña está formada por secciones: haz clic en el encabezado de una para plegarla, y otra vez para
abrirla. Al hacer clic en un título del panel izquierdo se abre la pestaña **Título**; al seleccionar un
elemento del menú vuelven sus **Propiedades**.

La rueda del ratón desplaza una pestaña y no cambia las listas, los campos numéricos ni los controles
deslizantes por los que pasa. Para cambiar un valor con la rueda, haz clic primero en su control.

La sección **Información** de un menú dice además si el disco se puede crear: **Comprobación Blu-ray:
listo** o **Comprobación Blu-ray: por corregir**, y **Detalles ›** enumera lo que hay que corregir y los
avisos. Mientras el proyecto no tenga ningún título, solo dice **Comprobación Blu-ray: ningún título por
ahora**.

## La barra de estado

A la izquierda, lo que al disco le falta todavía (por ejemplo **1 hueco de vídeo por llenar • Arrastra y
suelta tus vídeos**, y nada cuando cada vídeo está en su sitio), sustituido un momento por los mensajes: lo
que acaba de hacer un comando, o lo que ha hecho una tecla en la simulación. Más a la derecha, qué menú
está abierto cuando hay varios (**Menú 1 de 2**, o **Menú emergente de «Película»**), cuántos elementos hay
seleccionados y dónde está el ratón sobre el menú. Después, el botón **Ver** y el zoom (**−**, un control deslizante, **+**, el porcentaje y el botón
que ajusta el menú a la ventana, **Ctrl+0**).

**Ver** abre las opciones del editor:

* **Cuadrícula** (**Ctrl+'**), **Magnetismo**, **Zonas seguras**, **Enlaces de navegación**, **Números de
  los botones**, **Reglas y guías** (**Ctrl+R**), **Borrar guías** y **Paso de la cuadrícula**: ayudas para
  colocar las cosas, que nunca se graban ([Los menús](06-menus.md#cuadrícula-magnetismo-y-zonas-seguras));
* **Estado normal**, **Estado seleccionado**, **Estado activado**: muestran todos los botones del menú en
  ese estado;
* **100 %** (**Ctrl+1**): el menú a tamaño completo;
* **Panel de menús y títulos**, **Panel de capas**, **Panel de propiedades**: mostrarlos u ocultarlos;
* **Color principal**: el color de las ventanas de BDStyler (nunca el de tu disco);
* **Apariencia**: oscura, clara o la del sistema.

## El medidor de tamaño

El **medidor de tamaño**, en la barra de herramientas, te dice, mientras trabajas, hasta qué punto puede
llenarse el disco, sin abrir la ventana **Compilar el disco**. Dice, por ejemplo, **Disco: BD-25 (1080p)**
y, a la derecha, **≤ 18,4 GB / 25,0 GB**, encima de una barra: en un BD-25, con vídeo en 1080p (u otro
formato del disco), el disco puede ocupar *hasta* 18,4 GB de sus 25 GB. Sigue lo que haces un momento
después de tu último cambio: añadir o eliminar un título, analizar un vídeo, elegir una música o un vídeo para
un menú, cambiar su [duración](06-menus.md#la-duración-de-un-menú), el disco o el vídeo.

* **El tamaño es un máximo, nunca una promesa.** Antes de convertir los vídeos, BDStyler no puede saber
  cuánto espacio ocuparán. Con **Calidad estándar** y **Alta calidad** cuenta cada película a la
  velocidad más alta que permite el Blu-ray (40 Mbit/s; 16 Mbit/s para un
  [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental)); el disco real suele ser mucho más
  pequeño. El precio de tanta prudencia: unos 75 minutos de vídeo ya se leen como más de lo que *puede*
  contener un BD-25 (unos 35 minutos, como más de lo que puede contener un DVD-5). Por eso el texto dice
  **≤** y la barra está **rayada**. Un menú con un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) se cuenta con
  lo máximo que puede ocupar su clip. Con **Ajustado al disco**, los vídeos se convierten a la velocidad media
  calculada para llenar el disco: el tamaño mostrado es el del disco así calculado, y la barra es lisa.
* **El color** de la barra dice qué parte del disco es. El **color principal** de BDStyler (azul, salvo que
  hayas elegido otro): hasta el 90 % de su espacio. **Ámbar**: por encima del 90 % (todavía no se ha
  grabado ningún disco lleno casi hasta su capacidad: consulta
  [Compatibilidad y límites](../../advanced-guide/10-compatibility-and-limits.md#burning); deja algo de
  margen), o más de lo que contiene el disco elegido pero menos de lo que contendría un disco de dos capas
  de su misma clase (BD-50, DVD-9). **Rojo**: ni siquiera ese disco de dos capas podría contenerlo. Un vídeo
  ajustado a un disco que llena ocupa cerca del 97 % de él, así que se lee en ámbar.
* **—** en lugar del tamaño, con una barra vacía: BDStyler todavía no tiene ninguna cifra. Pasa el ratón
  por el medidor para ver por qué: un título no se ha analizado (**Volver a analizar**), no se conoce la
  duración de la música de un menú, o el proyecto todavía no se puede compilar (un título sin vídeo, un
  menú sin botones…): la información emergente da el primer problema.
* **La información emergente** dice todo esto con palabras: el tamaño, cómo se convertirán los vídeos,
  lo que daría **Ajustado al disco** cuando el tamaño puede ser excesivo (su velocidad media), un aviso
  cuando esa velocidad es demasiado baja para la alta definición, y la advertencia sobre un disco casi
  lleno. Las primeras líneas son las de las **Comprobaciones** de la ventana **Compilar el disco**
  ([Crear el disco](09-making-the-disc.md#las-comprobaciones)).

**Haz clic en el medidor** para elegir el **Tipo de disco** (**BD-25**, **BD-50** o, desde la 2.6.0,
**DVD-5 AVCHD** y **DVD-9 AVCHD**, [discos en DVD
experimentales](09-making-the-disc.md#discos-avchd-en-dvd-experimental)) y la **Calidad del vídeo**
(**Calidad estándar**, **Alta calidad** o **Ajustado al disco**) sin abrir la ventana: la cifra cambia al
instante. Cada elección es un paso que **Deshacer** revierte. El medidor está atenuado, con el motivo en su
información emergente, mientras la ventana **Compilar el disco** está abierta: cierra la ventana para
cambiar el disco.

El medidor cuenta un disco tal como se escribirá de verdad, no uno en **Modo borrador**.

## La vista Archivo

**Archivo**, en la barra de título, abre la **vista Archivo**, que ocupa toda la ventana; la flecha de
arriba a la izquierda, o **Esc**, te devuelve al proyecto. BDStyler se abre en su página **Inicio** cuando
arranca sin ningún proyecto que abrir. La lista de la izquierda contiene:

* **Inicio**: las primeras plantillas, para empezar un proyecto nuevo con un clic, y tus proyectos
  recientes.
* **Nuevo** (**Ctrl+N**): todas las plantillas, con lo que contienen y sus combinaciones de colores; elige
  una y haz clic en **Crear el proyecto**. El cuadro de arriba busca entre las plantillas. Si el proyecto
  abierto tiene vídeos (o huecos por llenar), **Aplicar al proyecto abierto** le da en su lugar los menús de
  la plantilla elegida ([cómo](06-menus.md#dar-a-tu-proyecto-los-menús-de-una-plantilla)). **Importar una
  plantilla…** añade una plantilla que alguien te ha dado (un archivo `.bdtemplate`); tus propias plantillas
  se pueden exportar, renombrar y eliminar aquí.
* **Abrir**: **Abrir un proyecto…**, **Importar un proyecto de DVDStyler…** (experimental,
  [más abajo](#importar-un-proyecto-de-dvdstyler-experimental)) y tus proyectos recientes (diez como máximo).
* bajo **Proyecto y disco**: **Información** (el proyecto abierto y el disco que generará: ubicación,
  estado, tipo de disco, nombre del volumen, lo que el disco reproduce primero (**Al iniciar el disco**: el
  menú principal o un título), menús, títulos…, y **Abrir la carpeta del proyecto**), **Guardar**,
  **Guardar como** y **Guardar como plantilla**;
* bajo **Disco**: **Compilar el disco**, **Grabar una imagen ISO**, **Grabar una carpeta de disco** y
  **Diagnosticar un disco**.
* abajo: **Preferencias**, **Ayuda** (la versión de BDStyler y los enlaces de ayuda: consulta
  [Obtener ayuda](11-troubleshooting.md#obtener-ayuda)) y **Salir**.

La [referencia de comandos](../../reference/commands.md) (en inglés) enumera cada comando con su lugar y su
atajo de teclado.

## Importar un proyecto de DVDStyler (experimental)

Si hiciste un DVD con **DVDStyler**, BDStyler puede empezar un disco Blu-ray a partir de su proyecto, un
archivo `.dvds` (nuevo en la 2.11.0, solo en un ordenador). Es **experimental: nunca se ha probado con un
proyecto hecho por el propio DVDStyler**, y ningún disco hecho así se ha probado en un reproductor de salón.

1. Haz clic en **Archivo**, luego en **Abrir** y luego en **Importar un proyecto de DVDStyler…** (también está
   en la búsqueda de comandos y, en un Mac, en el menú **Archivo**). BDStyler pregunta primero qué hacer con
   los cambios del proyecto abierto.
2. Elige el archivo `.dvds`. BDStyler busca cada archivo donde el proyecto dice que está y después junto al
   archivo `.dvds`; para los que no encuentra, ofrece **Buscar en una carpeta…** o **Abrir sin ellos**.
3. Analiza los vídeos y abre el resultado como un proyecto nuevo. **Guárdalo**: el archivo `.dvds` no se
   modifica nunca.
4. Una ventana enumera lo que no se ha podido convertir tal como era. Léela y después comprueba los menús, los
   botones y las [flechas entre ellos](07-buttons.md#pasar-de-un-botón-a-otro-la-navegación) antes de grabar.

Se convierten los vídeos y sus capítulos, los archivos de subtítulos (SRT, ASS, SSA, WebVTT), los menús con su
fondo, su música, sus textos, formas, imágenes y botones, y lo que hacen los botones. Entre lo que no: los
pases de fotos, los cortes y los fundidos de los vídeos, los scripts y los ajustes de la codificación del DVD.
Más detalles en [files and settings](../../advanced-guide/06-files-and-settings.md#importing-a-dvdstyler-project-experimental)
(en inglés).

Siguiente: [Vídeos y títulos](05-videos-and-titles.md).
