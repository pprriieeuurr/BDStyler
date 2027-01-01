# 12. BDStyler en Android

BDStyler también funciona en teléfonos y tabletas Android (Android 8 o posterior, procesador Arm de 64
bits, que tienen casi todos los teléfonos recientes). Crea el disco en el teléfono; después grabas su
imagen ISO en un ordenador, porque los teléfonos no tienen grabadora de Blu-ray.

> [!WARNING]
> El disco rápido se ha probado en un teléfono. El **editor de proyectos** todavía no se ha usado nunca en
> un teléfono, y en una tableta solo se ha visto abrirse, en la tercera beta de la 2.0: guarda una copia de un
> proyecto antes de sobrescribirlo en el teléfono y, por favor, comunica lo que vaya mal.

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
  de una plantilla, [tuya](#tus-propias-plantillas) o de BDStyler; **Recuperar** devuelve los cambios que no se
  habían guardado.
* Tres pestañas: **Menús**, **Títulos** y **Disco**.
  * **Menús**: toca un elemento para seleccionarlo (mantén pulsado para
    [seleccionar varios](#seleccionar-varios-elementos-copiar-y-pegar)), arrastra la selección para moverla,
    arrastra la esquina de un elemento suelto para cambiar su tamaño. Añade textos, imágenes, formas y botones;
    ajusta sus colores, las acciones de los botones y su navegación; el fondo y la música del menú; añade,
    duplica o elimina menús, y elige el menú principal. Desde la 2.11.0, las acciones incluyen **Reproducir
    títulos seguidos** ([cómo](07-buttons.md#reproducir-títulos-seguidos)), **Reanudar la reproducción**
    ([experimental](07-buttons.md#el-botón-de-reanudar-experimental)) y la elección de un sonido o unos
    subtítulos **por su idioma** ([cómo](07-buttons.md#elegir-por-el-idioma)). Desde la 2.8.0, un vídeo puede
    reproducirse detrás de un menú (experimental, nunca probado en un reproductor): **Vídeo en bucle** en
    **Fondo**, luego **Vídeo** para elegir un archivo del teléfono, y
    **Ajuste**. El teléfono mide el vídeo y rechaza un archivo que no puede leer
    ([Un vídeo de fondo](06-menus.md#un-vídeo-de-fondo)). Un menú con música o con un vídeo tiene
    **Duración del menú (s, 0 = automática)**, y su música tiene **Fundido de entrada (s)** y
    **Fundido de salida (s)**, en segundos enteros ([La duración de un menú](06-menus.md#la-duración-de-un-menú)). Desde la 2.13.0, **Al final de su duración** decide lo que sigue a un menú (experimental: [Lo que sigue a un menú](06-menus.md#lo-que-sigue-a-un-menú)).
    Un botón que muestra un vídeo tiene la opción **Etiqueta**: **Dentro del botón**, **Debajo de la imagen**,
    **A la derecha de la imagen**, **A la izquierda de la imagen** o **Encima de la imagen**
    ([el texto separado de la imagen](07-buttons.md#el-texto-separado-de-la-imagen)). Arrastrar la placa mueve el
    botón entero; el texto solo no se puede mover en el teléfono, y **Colocado a mano** indica que en un ordenador se
    puso encima de la imagen.
    Un botón puede mostrar una imagen ([Los botones](07-buttons.md#imágenes-en-un-botón)):
    en su **Apariencia**, **Imagen de los tres estados** con su **Ajuste**, e **Imagen de este estado** para
    el estado elegido encima; **Elegir…** toma una imagen del teléfono y **Quitar** la quita. Una imagen
    que falta se dice bajo su nombre, y **Aplicar esta apariencia a los botones del menú** lleva las
    imágenes junto con los colores. Una imagen que falta o que no se puede leer deja la caja simple en ese
    botón, en el editor y en el disco, como en un ordenador; un disco cuya imagen está pero que la
    aplicación no puede dibujar porque falta ffmpeg no se crea, como con cualquier otra imagen de un menú.
    Los efectos de un texto, de una imagen y de una forma también se ajustan aquí, con
    los mismos campos y los mismos límites que en un ordenador: **Contorno**, **Sombra**, **Opacidad**,
    **Rotación** y **Degradado** (consulta [Los menús](06-menus.md#los-textos)), igual que el **Contorno** y la
    **Sombra** de la [etiqueta de un botón](07-buttons.md#el-contorno-y-la-sombra-de-la-etiqueta), debajo de su
    fuente. El menú se dibuja con ellos. Los botones **−** y **+** de un ángulo dan la vuelta: de 345 a 0, y de 0 a 345. Los dos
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
  * **Títulos**: añade vídeos o [un hueco vacío](05-videos-and-titles.md#añadir-un-hueco-vacío) que espera uno
    (**Añadir un hueco vacío**); elige el vídeo de un título o vuelve a leerlo (**Volver a analizar**: se conservan
    tus pistas y sus ajustes, mientras que elegir un vídeo las rehace; las versiones de la aplicación hasta
    la 2.10.5 no tienen este botón), ajusta sus capítulos (también capítulos automáticos, los del vídeo o los de
    un [archivo de capítulos](05-videos-and-titles.md#archivos-de-capítulos)), las páginas de su menú de capítulos (**Generar el menú de capítulos**, y después
    **Actualizar el menú de capítulos** cuando los capítulos cambian: páginas de 3 columnas por 2 filas,
    **Volver** al menú principal, el aspecto del menú principal, sin imagen del vídeo; consulta [Los
    menús](06-menus.md#gestionar-los-menús), las páginas todavía no se han probado en un reproductor, y nada
    lleva a la primera hasta que añades un botón **Ir a un menú** hacia ella), sus pistas de audio y sus
    subtítulos, y lo que ocurre al final. Su menú emergente está [más abajo](#el-menú-emergente-de-un-título).
    Bajo cada
    pista de subtítulos dibujada a partir de un texto (un archivo de subtítulos, una pista de texto del vídeo),
    **Color de las letras** y **Tamaño de las letras** le dan un aspecto propio en lugar del del disco (desde
    la 1.5.0); una pista de imágenes copiada conserva las imágenes que tiene, y una nota lo dice. **Desfase
    (ms)** mueve toda la pista en el tiempo, para cualquier pista que va al disco, también una copiada: un
    número positivo la retrasa, uno negativo la adelanta. El campo abre el teclado de letras, donde el signo
    menos está entre los símbolos, y los botones **−** y **+** la mueven de 100 en 100 ms (un número negativo escrito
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
    Un [pase de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) (experimental) creado en un
    ordenador muestra su número de fotos: puedes cambiar el nombre de sus capítulos, o poner un vídeo en su lugar
    con **Sustituir por un vídeo…**, pero no crear uno ni cambiar sus fotos, sus duraciones o su música.
  * **Disco**: el nombre del proyecto, la **Etiqueta del volumen** (el nombre del disco), el tipo de disco
    (desde la 2.6.0, también DVD-5 y DVD-9: [Discos AVCHD en
    DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental), experimental),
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

Lo que el teléfono no hace: agrupar o desagrupar elementos (un grupo hecho en un ordenador se selecciona y
se mueve como uno solo), crear o cambiar un pase de fotos, importar un proyecto de DVDStyler y grabar. Una forma
girada con otro ángulo que un cuarto de vuelta se dibuja girada, pero el marco que la rodea, el que arrastras y
cambias de tamaño, es el de su caja antes de girar.

### Seleccionar varios elementos, copiar y pegar

Desde la 2.11.0.

* **Toca** un elemento para seleccionarlo; un grupo hecho en un ordenador se selecciona entero, y un segundo
  toque se queda solo con ese elemento. **Mantén pulsado** para añadir un elemento a la selección, o para
  quitarlo de ella. Toca un espacio vacío para no seleccionar nada. En la lista de elementos bajo el menú (en
  una tableta, en las capas del panel lateral), un toque selecciona un solo elemento, y una pulsación larga lo
  añade a la selección o lo quita.
* Arrastra la selección para moverla como una sola; los elementos bloqueados se quedan donde están.
* Encima del menú, unos botones actúan sobre la selección: **Duplicar**, **Eliminar**, **Orden**, **Alinear**,
  **Distribuir** (con tres elementos o más), **Copiar** y **Cortar**; una vez copiado algo, **Pegar**. Varios
  elementos se alinean respecto a la caja que los contiene a todos, un elemento solo respecto al menú. En una
  tableta, copiar, cortar, pegar, alinear, distribuir y el orden están en la barra de herramientas, y un teclado
  también funciona: **Ctrl+C**, **Ctrl+X**, **Ctrl+V**, **Ctrl+A** (seleccionar todo), **Ctrl+D** (duplicar),
  **Supr**, **Esc** y las flechas para mover la selección (de 10 píxeles en 10 con **Mayús**).
* Lo que copias se puede pegar en otro menú, o en otro proyecto, mientras la aplicación siga abierta. Es el
  portapapeles propio de BDStyler, no el del teléfono: se pierde cuando Android cierra la aplicación, y nada
  pasa del teléfono al ordenador. Lo que se pega conserva su sitio, o se desplaza un poco cuando taparía
  exactamente un elemento. Los botones pegados juntos conservan las flechas entre ellos.

### Probar el disco en la pantalla

Desde la 2.11.0, **▶ Simular** (encima del menú; en una tableta, **Simular** en la barra de herramientas, o
**F5** en un teclado) reproduce el disco en la pantalla, como [en un ordenador](08-trying-the-disc.md).
Mientras tanto no se puede cambiar nada; **Volver a editar**, o el gesto Atrás, devuelve al editor, en el último
menú visto.

* Empieza en el menú mostrado (desde un menú emergente, con su película en reproducción y el menú abierto). No
  reproduce lo que el disco reproduce primero.
* Toca un botón del menú para pulsarlo, o usa el mando a distancia dibujado en la pantalla: **Top Menu**,
  **Menú emergente**, las flechas y **OK**, **Capítulo anterior**, **Capítulo siguiente** y **Final del
  título** (en un menú que tiene un final, **Fin de la duración del menú**). Un teclado también funciona (las flechas, **Intro**, **Inicio** para Top Menu, **RePág**, **AvPág**,
  **Fin** y **P**), igual que las flechas y el **OK** de un mando a distancia.
* Los vídeos no se muestran: una pantalla oscura da el título, el capítulo y las pistas, sobre una barra de los
  capítulos.
* Si el disco todavía no se puede crear, un mensaje dice por qué, y solo se prueban los menús: las flechas y los
  botones que llevan a un menú funcionan, los vídeos no empiezan.

### Tus propias plantillas

Desde la 2.11.0, el teléfono crea y guarda plantillas tuyas, como el ordenador.

* En el editor, **⋮ › Guardar como plantilla…** (en una tableta, **Archivo › Guardar como plantilla…**): dale un
  **Nombre** (y, si quieres, una **Descripción**) y después **Guardar la plantilla**. Se conservan los menús,
  con sus imágenes y su música; los vídeos, los subtítulos, los capítulos y los menús emergentes no: cada título
  pasa a ser un hueco que llenar.
* **Nuevo proyecto…** las enumera en **Mis plantillas**. El **⋮** de una ofrece **Exportar…** (un archivo
  `.bdtemplate`, el mismo que en un ordenador), **Renombrar…** y **Eliminar**. **Importar una plantilla…** añade
  una que te han dado, o que has exportado de tu ordenador. La parte **Disco de vídeos** solo ofrece las
  plantillas de BDStyler.
* Las plantillas se guardan dentro de la aplicación: desinstalarla, o borrar sus datos, las elimina. Exporta las
  que quieras conservar. Un proyecto creado a partir de una plantilla tuya recibe una copia de sus archivos, en
  `Download/BDStyler/Media/Templates`.

> [!WARNING]
> Seleccionar varios elementos, copiar y pegar, la simulación y tus propias plantillas todavía no se han probado
> en un teléfono ni en una tableta. Guarda una copia de un proyecto antes de cambiarlo.

### El menú emergente de un título

Un título puede tener un **menú emergente** (desde la 2.4.0, experimental): el menú que la tecla **Pop-up**
del mando a distancia abre sobre la película mientras se reproduce
([Vídeos y títulos](05-videos-and-titles.md#menú-emergente)). El teléfono hace el mismo que el ordenador.

* En la pestaña **Títulos**, bajo los subtítulos del título, **Crear el menú emergente** hace un menú ya
  preparado a partir de las pistas y los capítulos del título y de los demás vídeos, y lo abre en la pestaña **Menús**. **Editar el
  menú emergente** abre el que el título ya tiene.
* **Volver a crear el menú emergente** pone uno nuevo, ya preparado, en su lugar. Rara vez hace falta:
  mientras en el menú no hayas cambiado más que los colores y el contorno y la sombra de las etiquetas, sigue
  solo al título, como en el ordenador. Todo lo que hayas cambiado, incluidos los colores, el contorno y la
  sombra, se pierde al volver a crearlo. **Quitar el menú emergente** se lo quita al título. Ninguno de los dos
  pide confirmación: **Deshacer** recupera el menú.
* En la pestaña **Menús**, la lista de los menús lo tiene después de los demás, como **Menú emergente de
  «Película»**. Se edita como ellos, sobre una imagen de la película, o un gris oscuro cuando el teléfono no
  tiene ninguna que mostrar; eso nunca se graba. No se le pone nombre, ni fondo ni música. No se puede
  duplicar ni establecer como menú principal, y ningún botón puede llevar a él.
* **Cada botón lo cierra.** Uno sin acción solo hace eso, y dice **Cerrar el menú**. **Añadir una acción**
  empieza por un capítulo del mismo título. El número de una pista o de un capítulo se escribe, como para
  cualquier botón en el teléfono: las listas que el ordenador tiene para este menú no están aquí.
* Para ver el menú abrirse sobre la película antes de grabar, pulsa
  [**▶ Simular**](#probar-el-disco-en-la-pantalla) desde ese menú: la película se muestra como una pantalla
  oscura con su nombre.

> [!WARNING]
> Nada de esto se ha probado todavía en un teléfono ni en una tableta, y solo un reproductor ha mostrado un
> menú emergente, hecho en un ordenador. Y un proyecto guardado por esta versión de BDStyler, con menú
> emergente o sin él, ya no se puede abrir con la versión 2.10 ni con las anteriores, ni en un teléfono ni en
> un ordenador: actualiza BDStyler en cada uno.

## En una tableta

En una pantalla grande, el editor muestra **la ventana de la versión 2.0**, la del ordenador: los mismos
proyectos, los mismos cambios, los mismos discos. Lo que decide es el tamaño de la ventana, no el
dispositivo: al menos **840 dp de ancho y 480 dp de alto**. Una tableta en horizontal lo tiene. Un
teléfono en horizontal suele medir menos de 480 dp de alto, y una tableta en vertical o en pantalla
dividida suele medir menos de 840 dp de ancho: mantienen las tres pestañas de arriba, y la pantalla
cambia cuando se cambia el tamaño de la ventana, con el proyecto como estaba. En una tableta, toda la
aplicación (la lista de proyectos, la de vídeos, las licencias) toma los colores de la ventana.

* **Arriba**: el nombre del proyecto y si está guardado, el menú **Archivo** (guardar, guardar como,
  guardar como plantilla, compilar, cerrar), deshacer, rehacer, guardar y la **búsqueda de comandos** (con
  teclado: Alt+Q), que encuentra los comandos principales de la ventana por su nombre (Archivo, Edición, Añadir,
  Organizar, Menú y Ver, que incluye el zoom y los modos). A la derecha de la barra, dos botones muestran
  u ocultan el panel lateral y el inspector.
* **Barra de herramientas**: añadir un texto, una imagen, una forma o un botón; añadir vídeos o un menú;
  copiar, cortar y pegar; alinear, distribuir y ordenar lo seleccionado; **Simular**. A la derecha, el
  **indicador del disco** dice hasta dónde puede crecer el disco respecto al espacio de su tipo, en azul, ámbar o rojo;
  abre **Compilar**, con los ajustes, los colores, los problemas y la compilación.
* **A la izquierda**: los **menús**, como imágenes pequeñas (toca uno para abrirlo, mantén pulsado para
  duplicarlo, eliminarlo, hacerlo el menú principal o ajustar su navegación automática), los **títulos y
  vídeos** y las **capas** del menú: la de delante primero, con un ojo (mostrar u ocultar) y un candado
  (bloquear) en cada una, y un filtro por tipo.
* **En el centro**: el menú. Pellizca para hacer zoom, arrastra un dedo sobre el fondo gris para
  moverlo; la barra de abajo tiene el zoom (de 5 % a 800 %), 100 % y **Ajustar a la ventana**.
* **A la derecha**: el **inspector**: **Propiedades**, **Título**, **Navegación** y **Estilo** de lo
  seleccionado (el elemento, si no el menú, o el título elegido en el panel lateral). Los efectos de un
  elemento ([Los menús](06-menus.md#los-textos)) están en su pestaña **Estilo**: **Contorno** y **Sombra**
  de un texto o de la etiqueta de un botón, **Opacidad** de una imagen, **Degradado** y **Sombra** de una forma; la **Rotación** de una
  forma está en la sección **Forma** de la pestaña **Propiedades**. Con varios elementos seleccionados, dice
  cuántos, con botones para duplicarlos o eliminarlos; **Navegación** y **Estilo** son para un solo elemento.
* **El menú emergente de un título** ([más arriba](#el-menú-emergente-de-un-título)): los comandos que lo
  crean, lo abren, lo vuelven a crear y lo quitan están en la pestaña **Título** del inspector; los del menú
  que está en la pantalla están también en su pestaña **Propiedades**. La barra de estado dice entonces
  **Menú emergente de «Película»**, y la línea de ese título está marcada en el panel lateral, cuyas
  imágenes pequeñas son las de los demás menús.
* **Oscuro o claro**: **Ver**, en la barra de estado, ofrece **Según el sistema** (por defecto),
  **Oscuro** o **Claro**.

La ventana hace los mismos cambios que el editor del teléfono. Todavía no están, respecto al ordenador, entre otras cosas:
la cuadrícula y las zonas seguras, las reglas y las guías, agrupar elementos, la grabación
y un color principal distinto del azul. Los vídeos que elijas para un menú o un título siguen abriendo
la lista del teléfono, a pantalla completa.

Como en el teléfono, una forma girada con otro ángulo que un cuarto de vuelta se dibuja girada, pero el
marco que la rodea, el que arrastras y cambias de tamaño, es el de su caja antes de girar.

> [!WARNING]
> Una tableta ha mostrado esta ventana una vez, en la tercera beta de la 2.0 (se abrió con un proyecto
> nuevo), pero no se ha comunicado que se haya editado en una un proyecto entero, y esta versión solo se ha
> compilado y comprobado. Guarda una copia de un proyecto antes de guardar encima y comunica lo que se vea o
> funcione mal.

## El disco de prueba

**Compilar un disco de prueba** crea una película de 4 segundos con subtítulos y un menú, la compila y la
comprueba: una forma rápida de comprobar que BDStyler funciona en tu teléfono.

## Licencias

La pantalla **Licencias** muestra la licencia de cada componente que incluye la aplicación, ffmpeg
incluido.

Siguiente: [Glosario y preguntas](13-glossary-and-faq.md).
