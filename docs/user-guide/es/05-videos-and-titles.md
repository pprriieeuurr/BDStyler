# 5. Vídeos y títulos

Cada vídeo del disco es un **título**. Este capítulo muestra cómo añadirlos y cómo ajustar lo que el
espectador encontrará en cada uno: capítulos, pistas de sonido y subtítulos. Un título también puede ser un
[pase de fotos](#pases-de-fotos-experimental).

## Añadir vídeos

* Haz clic en **Añadir vídeos** en la barra de herramientas (o en el botón del encabezado
  **Títulos y vídeos**, a la izquierda) y elige uno o varios archivos.
* O arrastra los archivos desde tu gestor de archivos y suéltalos en la ventana.

BDStyler acepta los archivos de vídeo habituales: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`,
`.m4v`, `.wmv`, y cualquier otro archivo que ffmpeg lea (elige **Todos los archivos** en la ventana para
abrir).

Si el proyecto viene de una plantilla, los vídeos llenan primero sus **huecos** (los títulos que esperan
un vídeo), en el orden natural de sus nombres de archivo: `Episodio 2` va antes que `Episodio 10`. Pon
nombre a tus archivos en el orden que quieras, o llena los huecos uno a uno. Los vídeos que sobren se
convierten en títulos nuevos, al final de la lista.

### Asignar o sustituir un vídeo

* Haz doble clic en un hueco del panel izquierdo, o selecciónalo y haz clic en **Elegir el vídeo…** en la
  pestaña **Título**, a la derecha (o haz clic derecho en el hueco).
* En un título que ya tiene vídeo, el botón pone **Sustituir el vídeo…**. El título conserva su nombre, lo
  que viene después y los botones que llevan a él.

### Añadir un hueco vacío

Para una [plantilla tuya](06-menus.md#guardar-tus-menús-como-plantilla) con más títulos que los vídeos que
tienes, añade tú mismo **huecos vacíos**: haz clic en **Añadir un hueco vacío**, el botón del cuadrado
discontinuo del encabezado **Títulos y vídeos** (o haz clic derecho en ese encabezado y elígelo). Aparece un
título al final de la lista, con el nombre según su posición (**Vídeo 3** el tercero) y la indicación
**(por elegir)**. Cámbiale el nombre en la pestaña **Título** y dale en tu menú un botón que lo reproduzca
([Los botones](07-buttons.md)): hasta entonces ningún botón lleva a él. Los vídeos que añadas después
llenan primero los huecos libres.

### Los nombres de los vídeos

Un texto, o un botón, puede **mostrar el nombre de un vídeo**: al cambiar el nombre del título, se reescribe
al momento. Lo hacen el rótulo «Título de la película» y los botones de vídeo de las plantillas de BDStyler.
Para otro texto o botón, elige el vídeo en **Nombre del vídeo**, en la pestaña **Propiedades**. Escribir otro
texto a mano desvincula el vídeo; **Ctrl+Z** lo vuelve a vincular.

Los nombres pueden venir de una **lista**: un archivo de texto sin formato (no un RTF), un nombre por línea, en
el orden de los vídeos; una línea vacía conserva el nombre de ese vídeo.

* **Proyecto nuevo**: en la página **Nuevo**, marca **Nombrar los vídeos según una lista** y elige el archivo.
  BDStyler lo recuerda: cambia su contenido antes de crear el siguiente disco.
* **Proyecto abierto**: haz clic en el botón de la lista, arriba de **Títulos y vídeos** (o haz clic derecho en
  ese encabezado y elige **Nombrar los vídeos según una lista…**). Los botones que llevaban el nombre antiguo
  de un vídeo también lo siguen, salvo los de un menú emergente que hayas cambiado a mano. **Ctrl+Z** lo
  deshace todo.
* En la línea de comandos: [`bdstyler-cli new --names`](../../advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos).

### Quitar lo que no necesitas

* **Quitar los huecos vacíos**, un botón del encabezado **Títulos y vídeos** que aparece mientras haya
  alguno vacío, quita cada título que todavía no tiene vídeo, y los botones que llevaban a él, así como
  una página de vídeos que se queda sin ninguno (salvo si sin ella ya no se pudiera llegar a algún menú o
  vídeo); un botón que llevaba a una página así y que además elige una pista de audio o de subtítulos se
  conserva y lleva al menú principal. Lo que venía
  después se vuelve a enlazar: un título que pasaba a un hueco vacío pasa al siguiente vídeo que se queda, o
  vuelve al menú, y una [serie de títulos seguidos](07-buttons.md#reproducir-títulos-seguidos) pierde los
  huecos vacíos. En una serie de seis episodios de los que has llenado cuatro, **Reproducir todo** reproduce
  entonces esos cuatro.
* **Eliminar**, en el menú que abre un clic derecho sobre un título (o la tecla **Supr**), elimina ese
  título. Los botones que llevaban a él se quedan sin destino: su acción se lee **Reproducir un título (no
  encontrado)** en la pestaña **Propiedades**, y en el disco no harían nada. Dales otra acción, o
  elimínalos también. Una serie de títulos seguidos simplemente lo pierde. Si el título iniciaba el disco
  ([más abajo](#reproducción)), el disco vuelve a iniciarse en el menú principal.

## Pases de fotos (experimental)

Un título también puede ser un **pase de fotos**: tus fotos, una tras otra, con música si quieres. Nuevo en la
2.11.0, **experimental: nunca probado en un reproductor de salón**.

### Crear un pase de fotos

* Haz clic derecho en el encabezado **Títulos y vídeos**, a la izquierda (o en un espacio vacío de su lista),
  elige **Añadir un pase de fotos…** y después elige las fotos. El comando también está en la búsqueda de
  comandos (**Alt+Q**, **⌥Q** en un Mac) y en el menú **Títulos** de un Mac; la barra de herramientas no tiene
  ningún botón para él.
* El título se añade al final de la lista, con el nombre **Pase de fotos**. Las fotos se ordenan por el nombre
  de sus archivos, `IMG_2` antes que `IMG_10`.
* Un hueco de una plantilla, un título todavía sin vídeo, puede recibir en su lugar un pase de fotos: **Elegir
  fotos…**, en su pestaña **Título** o en su menú del clic derecho. Conserva su nombre, lo que ocurre al final
  y los botones que llevan a él.

BDStyler acepta imágenes JPEG, PNG, WebP, BMP, TIFF y GIF (de un GIF o un PNG animado, solo la primera imagen;
ni WebP animado ni HEIC). Una foto hecha con la cámara en vertical se endereza. Un pase de fotos admite 999
fotos como máximo.

### Sus fotos, sus duraciones y su música

Selecciona el título: la pestaña **Título** enumera sus fotos en **Fotos**, con la miniatura y la duración de
cada una.

* **Añadir…** y **Quitar** añaden y quitan fotos; las flechas **Subir** y **Bajar**, o arrastrar una fila,
  cambian su orden. Las imágenes que arrastres desde tu gestor de archivos van donde las sueltes. Las teclas
  **Supr** (quitar), **Ctrl+↑** y **Ctrl+↓** (mover, **⌘** en un Mac) y **Ctrl+A** (seleccionar todo)
  funcionan en la lista.
* **Duración**: cuánto tiempo se muestra cada foto seleccionada, 5 segundos al principio, fundidos incluidos.
  **Aplicar a todas las fotos** da ese tiempo a todas.
* **Transición**: **Fundido encadenado** de una foto a la siguiente (por defecto), con la **Duración del
  fundido** (1 segundo al principio, de 0,2 a 5), o **Corte directo**. Una foto se queda al menos 1 segundo y
  al menos el doble del fundido: BDStyler alarga las más cortas, y lo dice.
* **Ajuste**: **Ajustar dentro** (por defecto: la foto entera, con bandas negras alrededor si su forma es
  otra), **Rellenar (recortar)** o **Estirar**.
* **Música**: **Elegir…** toma un archivo de sonido, que se repite hasta el final del pase de fotos y luego se
  apaga con un fundido; **Quitar** la quita. Sin música, el pase de fotos es silencioso.

Cada cambio es un paso de **Ctrl+Z**. Una foto que falta o que no se puede leer lo dice en su fila.

**Sustituir por un vídeo…**, en la pestaña **Título**, bajo **Archivo**, vuelve a convertir el título en un
vídeo: después de una pregunta, quita las fotos, sus duraciones y la música (**Ctrl+Z** las recupera). Un pase
de fotos no necesita análisis, y no tiene ajustes de vídeo, de desentrelazado ni de pistas de audio. Los
archivos de subtítulos y el menú emergente funcionan como con un vídeo.

### En el disco

* **Cada foto es un capítulo** (**Foto 1**, **Foto 2**…), de modo que las teclas **Siguiente** y **Anterior**
  del mando pasan de una foto a otra. Puedes cambiar el nombre de esos capítulos, pero no añadirlos, moverlos ni
  eliminarlos.
* Cuando compilas, BDStyler crea primero el vídeo del pase de fotos y luego lo codifica como cualquier vídeo.
  Esto ocupa algo de espacio de más en la carpeta del disco mientras trabaja
  ([Crear el disco](09-making-the-disc.md#compilar)).
* Las comprobaciones avisan de que el pase de fotos es experimental, y detienen la compilación si falta una
  foto o la música (vuelve a abrir el proyecto para buscar en una carpeta los archivos que faltan). Una foto o
  una música que no se puede leer detiene la compilación cuando BDStyler llega a ella, con un mensaje que dice
  cuál.
* La aplicación de **Android** muestra un pase de fotos hecho en un ordenador y lo compila, pero no puede crear
  uno ni cambiar sus fotos ([en Android](12-android.md)). Una
  [plantilla](06-menus.md#guardar-tus-menús-como-plantilla) hecha a partir del proyecto deja en su lugar un
  hueco de vídeo vacío.

## El análisis de un vídeo

Cuando se añade un vídeo, BDStyler lo lee con ffprobe: su duración, su imagen, sus pistas de sonido, sus
subtítulos y sus capítulos. El resultado se muestra con un punto de color delante del título, en el panel
izquierdo, y con palabras junto a **Análisis** en la pestaña **Título**:

* **○ vídeo por elegir** (punto gris; ámbar en el próximo hueco que toca llenar): un hueco de una
  plantilla, todavía sin vídeo.
* **✓ conforme** (punto verde): la imagen y el sonido ya siguen las reglas del Blu-ray.
* **↻ por convertir** (punto ámbar): el vídeo se convertirá al crear el disco. Es lo normal en casi todos
  los vídeos: los teléfonos, las cámaras e internet usan otros formatos distintos del Blu-ray.
* **⚠ copia forzada** (punto ámbar): el vídeo se copia sin recodificar aunque no pasa las comprobaciones de
  una copia: has marcado **Forzar copia** en la pestaña **Título**.
* **✗ ninguna pista de vídeo** (punto rojo): el archivo no contiene imagen, por ejemplo un archivo de
  sonido.
* **✗ copia forzada imposible** (punto rojo): el disco no puede aceptar ese vídeo tal cual, la compilación
  se detendría.
* **? sin analizar** (punto gris): ffprobe no ha podido leer el archivo, o no se encuentra ffmpeg. El
  título se añade igualmente, y la barra de estado dice qué ha fallado. Sin ffprobe (ffmpeg no instalado, o
  su carpeta sin indicar), un cuadro lo dice y propone abrir las **Preferencias**.

El punto es redondo para ✓ y ○ y tiene una forma propia para los demás, de modo que el color no sea la única
señal: un rombo para ↻, un cuadrado para ⚠, un triángulo para ✗ y una barra corta para ?. Un título marcado
con ↻, ⚠ o ✗ lo dice además con palabras después de su nombre, cuando el panel es lo bastante ancho, y la
información emergente de cada título también lo hace.
Señala el título para leer el detalle, o haz clic en **Informe…** en la pestaña **Título** (**Informe de
análisis…** en el menú que abre un clic derecho sobre el título) para ver el informe completo de cada pista.
Para un vídeo que no está a la velocidad de imagen del disco, el informe dice además qué se hace con sus
imágenes (**Fotogramas: …**, justo bajo la línea del vídeo), y para un vídeo hecho de medias imágenes
(campos), si se desentrelazará (**Desentrelazado: …**). **Volver a analizar** vuelve a leer el archivo,
después de sustituirlo o de reparar ffmpeg.

## La pestaña Título

Selecciona un título en el panel izquierdo: la pestaña **Título** del panel Propiedades, a la derecha,
muestra todo lo que le afecta, en secciones que puedes plegar. Cada cambio se deshace con **Ctrl+Z**.

![La pestaña Título: el nombre, el archivo y su análisis, si el título inicia el disco y lo que ocurre al final, los capítulos y las pistas de audio y de subtítulos](../../images/es/title-panel.webp)

### Nombre, archivo y análisis

* **Nombre**: el nombre del título en BDStyler (en el panel izquierdo, en las acciones de los botones). El
  espectador solo lo ve en los textos que [lo muestran](#los-nombres-de-los-vídeos).
* **Archivo**: el vídeo, con **Elegir el vídeo…** (o **Sustituir el vídeo…**).
* **Análisis**: el resultado del análisis, con **Volver a analizar** e **Informe…**.

### Reproducción

* **Reproducir al iniciar el disco**: el disco empieza por este título, antes de cualquier menú: una
  introducción a la que sigue el menú, o la propia película. Cuando el título termina, el reproductor va
  adonde dice **Al final** (el menú principal, por defecto), y la tecla **Top Menu** sigue mostrando el
  menú principal. Un solo título a la vez inicia el disco: si marcas la casilla en otro título, este se
  queda con el inicio, y si la desmarcas, el disco vuelve a iniciarse en el menú principal. El comando
  también está en el menú del clic derecho sobre el título, y el panel izquierdo escribe **inicia el
  disco** en el título que lo inicia. BDStyler no bloquea ninguna tecla del mando durante ese título, así
  que, según el reproductor, el espectador podría saltárselo. **Un disco que se inicia con un título
  todavía no se ha probado en un reproductor**; la simulación tampoco lo reproduce, porque parte del menú
  abierto.
* **Al final**: lo que hace el reproductor cuando termina el título:
  * **Volver al menú principal** (la opción habitual);
  * **Menú «…»**: otro menú, como el de capítulos o el de extras;
  * **Reproducir «…»**: otro título, para encadenar episodios o los momentos de una boda (un botón también
    puede reproducir varios [títulos seguidos](07-buttons.md#reproducir-títulos-seguidos), sin cambiar lo que
    hace cada título al terminar cuando se reproduce solo);
  * **Detener la reproducción**.
* **Vídeo**: cómo se trata la imagen.
  * **Automático (convertir si es necesario)**: el vídeo se convierte al formato Blu-ray. Deja esta
    opción.
  * **Recodificar siempre**: hoy es igual que **Automático**: la imagen siempre se convierte.
  * **Copiar sin recodificar (experimental)**: un vídeo que ya está en el formato Blu-ray del disco se
    copia tal cual, sin ninguna pérdida y mucho más rápido. BDStyler lo comprueba imagen por imagen; si no
    sirve, se convierte igualmente, con un aviso que dice por qué. Desde BDStyler 1.3.0, los formatos que
    se pueden copiar son los vídeos H.264 que son:
    * **1920 × 1080, progresivos, a 23,976** imágenes por segundo;
    * **1440 × 1080, progresivos, a 23,976**, con píxeles marcados 4:3 (la imagen se muestra en 16:9: así
      graban algunas videocámaras);
    * **1920 × 1080, entrelazados, a 25 o 29,97** imágenes por segundo, en un disco a la misma velocidad
      (un vídeo entrelazado de verdad: sus medias imágenes se conservan tal como las tiene el archivo);
    * en un **disco 720p** ([más abajo](#conviene-saber)), **1280 × 720, progresivos**, a la velocidad del
      disco (23,976, 50 o 59,94).

    Un vídeo de otro tamaño, de otra velocidad que la del disco, o de otro formato que el del disco (un
    vídeo 720p en un disco 1080, o a la inversa) se convierte; también se convierte un vídeo a 24 imágenes
    por segundo, una velocidad que la biblioteca que escribe el disco no puede declarar. Un vídeo codificado
    en medias imágenes separadas (field pictures, una codificación que usan algunas cámaras y grabaciones de
    televisión) tampoco se reconoce como copiable. Las imágenes completas marcadas como entrelazadas
    (algunas cámaras y archivos de televisión, y lo que escribe el propio BDStyler a 25 y 29,97) sí: en 1920
    × 1080 a 25 o 29,97, BDStyler lee cómo están codificadas y copia el vídeo como uno entrelazado (un
    título añadido con una versión anterior necesita **Volver a analizar**). Un archivo de una cámara o de
    la televisión puede no cumplir todas las reglas de la copia: las comprobaciones de un título dicen cuál
    le falta. **Todos los formatos son experimentales**: un vídeo 1080p a 23,976 copiado ha sido reproducido
    por dos reproductores de salón, y **ningún otro formato copiado se ha probado todavía en ningún
    reproductor**: prueba un disco así en el tuyo. Para un [disco en
    DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental), tampoco sirve un vídeo cuya tasa media, o
    cuya tasa máxima anunciada, supera los 16 Mbit/s.

    Un vídeo que no pasa las comprobaciones se puede copiar igualmente: marca **Forzar copia (por tu cuenta
    y riesgo)**, bajo el ajuste **Vídeo** (la casilla está disponible mientras el título esté en **Copiar
    sin recodificar**). Solo cuenta lo que el disco declara: H.264, el tamaño, el tipo de barrido y la
    velocidad de imagen de uno de los formatos de arriba (con dos excepciones fuera de la norma, descritas
    más abajo). El título muestra entonces **⚠ copia forzada** junto a **Análisis**, y en la lista **Títulos
    y vídeos** tiene un punto ámbar y las mismas palabras después de su nombre. Si el disco no puede aceptar
    el vídeo tal cual (un vídeo de 720p en un disco de 1080, por ejemplo) o el título pide convertirlo
    (**Desentrelazar siempre**), el título muestra **✗ copia forzada imposible** en los mismos sitios, con
    un punto rojo, y la información emergente de la lista dice por qué; la compilación se detiene al
    principio, diciendo por qué y qué hacer (cuando el vídeo tiene el formato de otro disco distinto del
    tuyo, el mensaje nombra el disco que hay que elegir en la ventana de compilación: un vídeo de 1280 × 720
    a 50 imágenes por segundo pide un disco de 720p a 50): no se codifica ningún vídeo en lugar de la copia.
    Lo mismo ocurre cuando el examen del clip copiado descubre que no se puede usar (capítulos en la misma
    imagen clave, una primera imagen que no puede pasar a ser IDR). Sin la casilla, un vídeo que este examen
    rechaza se recodifica; el informe de la compilación lo dice, y dice también cuándo marcar la casilla
    habría conservado la copia. **Ninguna copia forzada se ha probado en un reproductor.**

    **1080p a 25 o 29,97 imágenes por segundo (experimental, fuera de la norma Blu-ray).** Muchas cámaras,
    teléfonos y programas de edición escriben H.264 de 1920 × 1080 en imágenes progresivas a 25 o 29,97.
    Blu-ray solo tiene esas velocidades en 1080i, así que un vídeo así normalmente se convierte. Con
    **Forzar copia** pasa tal cual a un disco **1080** de la misma velocidad (un Blu-ray o un DVD): elige
    esa velocidad en la ventana de compilación. Solo los archivos de ese título lo declaran en 1080p; los
    menús y los demás títulos conservan el 1080i del disco. Se rechaza un vídeo que su archivo pida girar.
    Las comprobaciones de la compilación lo avisan. **No se ha probado ningún reproductor con un disco así,
    y el tuyo puede negarse a reproducirlo**: prueba uno en un disco regrabable antes de grabar varios.

    **1080p a 50 o 59,94 imágenes por segundo (experimental, fuera de la norma Blu-ray).** Muchas cámaras
    graban H.264 progresivo de 1920 × 1080 a 50 o 59,94 imágenes por segundo (a menudo como archivos `.MTS`).
    Blu-ray no tiene 1080p a esas velocidades, así que un vídeo así normalmente se convierte. Con **Forzar
    copia** pasa tal cual a un Blu-ray **1080** (no a un DVD), sea cual sea la velocidad del disco. El vídeo debe ser H.264
    (perfil Main o High, 4:2:0 de 8 bits, nivel 4.2 como máximo), de 1920 × 1080, progresivo, a una velocidad
    constante de 50 o 59,94 imágenes por segundo (las 60 exactas no son posibles). Tampoco puede superar de
    media los 40 Mbit/s de vídeo (los archivos de algunas cámaras llevan 50 o más) ni ser un vídeo que su
    archivo pida girar, como el grabado con un teléfono sostenido en vertical: una copia no endereza las
    imágenes. En ambos casos la compilación se detiene: deja la casilla sin marcar y ese vídeo se convierte.
    Solo los archivos de ese
    título lo declaran; los menús y los demás títulos conservan el formato y la velocidad del disco. Las
    comprobaciones de la compilación lo avisan, y el informe del título dice que está fuera de la norma.
    **Ningún reproductor se ha
    probado con un disco así, y el tuyo puede negarse a reproducirlo**: prueba uno en un disco regrabable
    (BD-RE) antes de grabar varios. Un disco 720p no lo admite.

    Un vídeo que empieza con una imagen I que no es una imagen IDR (una película cortada en mitad de un
    grupo de imágenes, como la deja una herramienta que corta sin codificar) no puede iniciar un disco tal
    cual. Una copia forzada convierte esa primera imagen en una imagen IDR, sin recodificar nada: la
    numeración de las imágenes se reescribe desde la primera hasta la siguiente imagen IDR, es decir, para
    la mayoría de estas películas (cortadas de una codificación x264 con GOP abiertos), en todo el vídeo;
    las pocas imágenes que preceden a la primera en pantalla, 16 como máximo, se eliminan; las demás
    imágenes son exactamente las de la fuente. No se decodifica ni se codifica nada, pero el vídeo se lee
    y se escribe una vez más: cuenta con aproximadamente un minuto por cada 3 o 4 GB de vídeo cuando se
    reescribe todo el vídeo (varios minutos para un largometraje), con mucho menos cuando otra imagen IDR
    sigue de cerca al principio, y con unos diez segundos más para la comprobación (decodificar hasta 15
    segundos del resultado). Mientras dura, el paso necesita en la carpeta de trabajo espacio para una
    copia más del vídeo. Una nota dice cuántas imágenes se eliminaron y hasta dónde se reescribió la
    numeración. Cuando no es posible (la mayoría de los vídeos en CAVLC, que x264 escribe con cabac=0,
    imágenes codificadas en campos, o una primera imagen a la que le faltan los conjuntos de parámetros y
    que una segunda copia del vídeo no puede proporcionar), la compilación se detiene y dice por qué. Sin
    la casilla, un vídeo así se recodifica, como antes. **Tampoco esto se ha probado en un reproductor.**
* **Desentrelazado**: lo que se hace con un vídeo grabado en medias imágenes (videocámaras antiguas,
  grabaciones de televisión, DVD) cuando se convierte.
  * **Automático (según el análisis)**: el vídeo se desentrelaza si el análisis dice que está entrelazado,
    y se deja tal cual en caso contrario. Deja esta opción. Una película telecinada (24 imágenes por
    segundo repartidas en 29,97) no se reconoce. Un vídeo hecho de imágenes completas que se grabó como
    si fuera entrelazado (algunas videocámaras y archivos de televisión lo hacen, «PsF») también se
    desentrelaza, para nada: elige **No desentrelazar** para él.
  * **No desentrelazar**: el vídeo se convierte tal cual; uno entrelazado conserva finas rayas
    horizontales en los movimientos.
  * **Desentrelazar siempre**: para un archivo que el análisis llama progresivo pero cuyas imágenes
    muestran esas rayas. En un vídeo realmente progresivo, la imagen pierde un poco de nitidez vertical.
  * **1080i nativo (experimental)**: el vídeo se escribe como 1080i real, hecho de medias imágenes
    (campos). **Probado solo en parte en un único reproductor** (a 25 imágenes por segundo, con las medias
    imágenes de un vídeo entrelazado conservadas: el disco arrancó y la película se reprodujo, nada más se
    comprobó), y **todavía no probado en un reproductor** a 29,97 ni con medias imágenes construidas a partir de
    un vídeo progresivo, así que úsalo para un disco de prueba, no para un disco del que dependes. Solo funciona en un disco **1080** a **25 o 29,97 imágenes por segundo** (un
    proyecto nuevo es un disco 1080 a 23,976: cámbialo con **Fotogramas** en la ventana **Compilar el
    disco**, consulta [Crear el disco](09-making-the-disc.md#codificación)), y en uno de dos casos. Un
    vídeo **entrelazado** que ya es de 1920 × 1080, en los colores 4:2:0 habituales, a la misma velocidad
    que el disco (1080i a 25 en un disco a 25, a 29,97 en un disco a 29,97) conserva sus medias imágenes
    en lugar de desentrelazarse. Un vídeo **progresivo** al doble de la velocidad del disco (50 imágenes
    por segundo en un disco a 25, 59,94 o 60 en un disco a 29,97) tiene cada una de sus imágenes
    convertida en una media imagen, de modo que se conserva todo su movimiento; sin esta opción, se
    descartaría la mitad de sus imágenes. En los demás casos BDStyler actúa como en **Automático** y las
    comprobaciones dicen por qué (lo mismo ocurre con un disco 720p, que no tiene medias imágenes en
    absoluto). Con **Copiar sin recodificar**, un vídeo entrelazado que la copia acepta (arriba) se copia
    con sus medias imágenes, que es lo que pide esta opción; un vídeo progresivo que habría que tejer en
    medias imágenes no se puede copiar, y se convierte. La [guía
    avanzada](../../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental) (en
    inglés) da los detalles.

  La imagen mostrada sobre los capítulos está desentrelazada, o no, como lo haría una codificación del
  título. Un vídeo copiado sin recodificar no pasa por ningún filtro, así que no se desentrelaza y uno
  entrelazado conserva sus medias imágenes, sea cual sea la imagen que muestre sobre los capítulos. Con
  **Desentrelazar siempre**, BDStyler convierte el vídeo en lugar de copiarlo, y lo dice (en un título cuya
  copia es forzada, la compilación se detiene en su lugar).

### Menú emergente

Un **menú emergente** se abre sobre la película mientras se reproduce: el espectador pulsa la tecla
**Pop-up** del mando a distancia, cambia el idioma, los subtítulos o el capítulo, y la película sigue detrás
del menú todo ese tiempo. Ahorra un rodeo por el menú principal. Cada título tiene el suyo; durante un título
que no lo tiene, la tecla no hace nada.

> [!WARNING]
> **Los menús emergentes son experimentales: se han probado en muy pocos reproductores.** Unos programas
> vuelven a leer los discos y encuentran en ellos el menú que BDStyler ha querido, lo que no dice qué hace
> con él un reproductor de salón. Prueba un disco así en el tuyo, si puedes en un
> [disco regrabable](10-burning.md#qué-disco-comprar), antes de grabar varios.

* **Crear el menú emergente** hace uno ya preparado y lo abre en el editor. Es una barra oscura al pie de la
  imagen, que contiene:
  * una fila para el **sonido**, si el título tiene más de una pista de audio en el disco: un botón por
    pista, con el nombre de su idioma;
  * una fila para los **subtítulos**, si el título los tiene en el disco: **Ninguno**, y luego un botón por
    pista;
  * una fila para los **capítulos**, si el título tiene más de uno: un botón por capítulo, con su número (los
    60 primeros como mucho);
  * una fila para los **vídeos**, si el disco tiene otros: un botón por vídeo, con su nombre (si es largo,
    se corta);
  * **Menú principal**, si el disco tiene un menú, **Desde el principio**, que vuelve a reproducir el
    título desde el comienzo, y **Cerrar**.

  Cuando no caben todos, los últimos capítulos o vídeos se quedan sin botón.
* **Editar el menú emergente**, que ocupa el lugar del primer botón, abre el menú del título en el editor. Se
  cambia como los demás: [Los menús](06-menus.md#el-menú-emergente-de-un-título) dice qué tiene de diferente,
  y [Los botones](07-buttons.md#en-el-menú-emergente-de-un-título), lo que hacen sus botones.
* **Volver a crear el menú emergente** pone uno nuevo, ya preparado, en su lugar. Rara vez hace falta:
  mientras en el menú no hayas cambiado más que los colores y el contorno y la sombra de las etiquetas,
  sigue solo al título (sus pistas, sus capítulos, su vídeo, y los demás vídeos del disco: añadidos,
  quitados o renombrados). Un menú que hayas cambiado de otra manera se queda como lo dejaste: volver a
  crearlo lo pone al día, y lo que hayas cambiado en él se pierde (**Ctrl+Z** lo recupera).
* **Quitar el menú emergente** se lo quita al título, una vez que lo has confirmado.

El menú del clic derecho sobre un título, en el panel izquierdo, también crea, edita y quita su menú
emergente, y la línea de un título que lo tiene dice **menú emergente**.

Muchos mandos tienen una sola tecla para los dos menús (**TOP MENU / POP-UP MENU**). Durante un título que
tiene un menú emergente, esa tecla lo abre y no va al menú principal: por eso el que viene preparado tiene un
botón **Menú principal**. Si dibujas el tuyo, conserva un botón así.

Un menú emergente tiene el tamaño de las imágenes del disco. Un vídeo que se **copia** con otro tamaño
(1440 × 1080: consulta **Vídeo**, más arriba) conserva el suyo, y un reproductor puede entonces no mostrar el
menú; las comprobaciones lo dicen. Vuelve a poner **Vídeo** en **Automático** para ese título.

### Capítulos

La lista de capítulos, cada uno con su instante de inicio y un nombre opcional. Los instantes se escriben
`horas:minutos:segundos.milisegundos`, como `00:05:30.000` para cinco minutos y medio.

* Haz clic en un instante o en un nombre para cambiarlo.
* Escribe un instante en el campo bajo la lista y haz clic en **Añadir**; con el campo vacío, **Añadir**
  coloca un capítulo después del último.
* **Eliminar**, el botón de la papelera, elimina el capítulo seleccionado.
* Con el teclado, las flechas pasan de una celda a otra, aquí como en las tablas de pistas de más abajo,
  y **Tab** sale de la tabla (mientras escribes en una celda, **Tab** pasa a la siguiente).

Para crear los capítulos de una vez, despliega **Crear automáticamente**, bajo ese campo:

* **Crear capítulos** sustituye todos los capítulos por uno cada N minutos (elige N en **Cada**).
* **Usar los del archivo** recupera los capítulos que contiene el archivo de vídeo, si los tiene.
* **Importar un archivo de capítulos…** sustituye todos los capítulos por los de un archivo hecho aparte
  ([más abajo](#archivos-de-capítulos)).
* **Detectar** busca en el propio vídeo fotogramas negros, silencios o cambios de escena y sustituye todos
  los capítulos por los que encuentra
  ([más abajo](#detectar-los-capítulos-por-la-imagen-y-el-sonido)).

Dos capítulos no pueden empezar en el mismo instante, ni después del final del vídeo: BDStyler se niega y
dice por qué. Haz que el primer capítulo empiece en `00:00:00.000`, al principio del vídeo, como esperan
los reproductores.

Bajo la lista, **Generar el menú de capítulos…** (desde la 2.2.0) crea las páginas de un menú con un botón por
cada capítulo, con botones **Anterior**, **Siguiente** y **Volver** entre las páginas, para que no tengas que
colocar los botones uno a uno cuando un título tiene muchos capítulos. Pregunta cuántas columnas y filas tiene una
página (3 por 2 para empezar, como máximo 5 por 4), a qué menú lleva **Volver** (o ninguno: véase justo debajo)
y, como experimento, si cada botón muestra una imagen del vídeo (desde la 2.8.0, con el nombre del capítulo
[separado de la imagen](07-buttons.md#el-texto-separado-de-la-imagen) si quieres); las páginas se añaden después de
tu último menú, en un solo paso de deshacer, con el aspecto de tu menú principal (incluido un
[vídeo de fondo](06-menus.md#un-vídeo-de-fondo)). **Con Volver, todavía nada lleva a ellas**:
añade un botón **Ir a un menú** hacia la primera página, en el menú donde la quieras ([Los botones](07-buttons.md)).
El botón necesita un vídeo con al menos dos capítulos; las páginas con **Volver** necesitan además un proyecto que
tenga un menú. Cuando cambias los capítulos después, el mismo botón dice **Actualizar el menú de capítulos**:
añade o quita los botones y las páginas que los capítulos necesitan, y no toca lo que hayas cambiado en las
páginas. Las comprobaciones previas a la compilación avisan cuando las páginas están desfasadas, y el mismo comando
está en el menú del clic derecho del título, en la búsqueda de comandos y, en un Mac, en el menú **Títulos** de la
barra de menús. Estas páginas todavía no se han probado en un reproductor
([Los menús](06-menus.md#gestionar-los-menús) explica qué son y qué hacer con ellas).

**Páginas de capítulos como menú del disco.** En un ordenador, la lista **El botón Volver lleva a** ofrece también
**Ninguno: las páginas son el menú del disco** (ya elegido cuando tu menú principal es una página de un menú de
capítulos). Elígelo cuando el disco no necesite otro menú: las páginas no tienen entonces **Volver**, la primera
pasa a ser el menú principal y no hay ningún botón que colocar. Haz lo mismo con otros títulos y sus páginas
forman una sola serie, en el orden de los títulos: **Siguiente**, en la última página de un título, lleva a la
primera página del título que sigue, y **Anterior** vuelve atrás. Un título con pocos capítulos da una sola página;
solo tiene **Anterior** o **Siguiente** cuando hay otros títulos en la serie. Un menú principal vacío, como
el de un proyecto nuevo, se elimina; uno con contenido se queda, pero ya nada lleva a él. Un título que ya tiene
páginas de capítulos ofrece en su lugar **Actualizar el menú de capítulos**, que conserva su **Volver**: elimina
esas páginas, genéralas de nuevo como arriba y solo después elimina tu antiguo menú principal, cuyo aspecto copian
las páginas nuevas. Si el ajuste **Al final** de un título, o un botón de un menú conservado, llevaba a uno de los
menús eliminados, elige de nuevo su destino: las comprobaciones de **Compilar el disco** lo señalan.

#### Archivos de capítulos

Un vídeo sin capítulos propios (la mayoría de los archivos `.ts`, por ejemplo) puede tomar los de un archivo que
haya escrito otro programa, sin volver a empaquetarlo. BDStyler lee estas formas, se llame como se llame el
archivo:

* el texto sencillo de OGM, mkvmerge y mkvextract (`CHAPTER01=00:05:30.000`, después `CHAPTER01NAME=…`);
* los capítulos XML de Matroska (MKVToolNix);
* el texto de metadatos de ffmpeg (`;FFMETADATA1`, después `[CHAPTER]`);
* un instante por línea, `HH:MM:SS.mmm` o `M:SS`, con un nombre detrás o sin él;
* un **número de fotograma** por línea, contado desde 0, con un nombre detrás o sin él: se convierte en un
  instante según la velocidad de imagen del vídeo, que por tanto debe ser constante.

Los capítulos del archivo sustituyen a los del título, en un solo paso para **Ctrl+Z**. Un instante posterior al
final del vídeo se omite, igual que un segundo capítulo en el mismo instante; el mensaje dice cuántos. Un archivo
que no se puede usar no cambia nada, y el mensaje dice por qué, con el número de línea cuando no se entiende una
línea de una lista, de un texto OGM o de los metadatos de ffmpeg, o cuando una línea de XML está mal formada. En
la línea de órdenes, `bdstyler-cli new` tiene la opción `--chapters VÍDEO=ARCHIVO`.

#### Colocar los capítulos en la imagen

Encima de la lista, el panel muestra **la imagen del vídeo** en un instante, para que puedas poner un
capítulo donde empieza una escena en lugar de adivinar su instante.

* Arrastra el control deslizante que hay bajo la imagen, o haz clic en él y usa las teclas: **←** y **→**
  avanzan o retroceden una imagen, **Mayús + ←** y **Mayús + →** un segundo, **RePág** y **AvPág** diez
  segundos, **Ctrl + RePág** y **Ctrl + AvPág** un minuto, **Inicio** y **Fin** van a la primera y a la
  última imagen. Los botones **−10 s** y **+10 s** a cada lado del control deslizante hacen lo mismo para
  diez segundos, y **−1 s**, **‹**, **›** y **+1 s** debajo de él para un segundo y una imagen.
* El instante entre los botones es el de la imagen mostrada, con la misma forma que la lista. Siempre es
  el instante de una imagen: a 23,976 imágenes por segundo, ninguna imagen empieza en `00:00:20.000`, así
  que al ir ahí se muestra la imagen de `00:00:20.020`. **Añadir**, con un instante escrito en el campo,
  añade exactamente el instante que has escrito.
* Una marca en el control deslizante muestra cada capítulo; el capítulo seleccionado tiene una más
  marcada.
* **Añadir aquí** añade un capítulo en el instante mostrado, y **Mover aquí** mueve allí el capítulo
  seleccionado. Cada uno es un paso de **Ctrl+Z**. Se aplican las negativas habituales: no se puede
  añadir un capítulo donde ya empieza otro.
* Seleccionar un capítulo de la lista muestra su imagen, y lo mismo hace hacer clic en el capítulo que ya
  está seleccionado, para volver a él después de mirar en otro sitio. También lo hace escribir un instante
  en el campo bajo la lista o cambiar un instante en la lista.

La imagen es la de **tu archivo de vídeo**. Al crear el disco, el codificador empieza un capítulo en una
imagen clave, la primera imagen en el instante del capítulo o después de él; un cambio de cadencia puede
desplazar esa imagen una posición. En un vídeo **copiado sin recodificar**, cada capítulo pasa a la imagen
clave más cercana del propio vídeo, que puede ser otra distinta de la que se muestra (dos capítulos que
caen en la misma imagen clave hacen que BDStyler codifique el vídeo en lugar de copiarlo); una nota bajo
la imagen lo dice.

Cuando no se puede mostrar ninguna imagen, un mensaje ocupa su lugar y dice por qué: el título es un hueco
de una plantilla que todavía espera su vídeo, el vídeo todavía no se ha analizado, no se encuentra el
archivo, o ffmpeg no ha podido leer una imagen. Los capítulos se pueden seguir escribiendo como antes.

> [!NOTE]
> Una plantilla cuyo menú tiene botones de capítulos necesita otros tantos capítulos. Cuando le das un
> vídeo sin capítulos, BDStyler reparte ese número de capítulos por igual a lo largo del vídeo. Nunca
> sustituye los capítulos reales de un vídeo.

#### Detectar los capítulos por la imagen y el sonido

**Detectar** busca los lugares donde termina una secuencia, en el propio vídeo, en lugar de cortarlo en
partes iguales: el fotograma negro de un fundido, el silencio entre dos programas, el corte de una
escena a otra. Sirve para una grabación de televisión, donde las pausas publicitarias son unos pocos
fotogramas negros y un momento de silencio, y para una película dividida en secuencias por fundidos. Está
en **Crear automáticamente**, bajo **Usar los del archivo**, con tres ajustes:

* **Método**
  * **Fotogramas negros**: un capítulo donde termina un fotograma negro. Los fundidos entre secuencias y,
    a menudo, las pausas de una grabación.
  * **Silencios**: un capítulo donde termina un silencio. Escucha la primera pista de sonido del título
    que va al disco (marcada en **Pistas de audio**), la que un reproductor reproduce por defecto.
  * **Negro y silencio**: un capítulo solo donde coinciden un fotograma negro y un silencio, en el momento
    en que termina el primero de los dos. Encuentra menos lugares, y los más probables de ser una pausa:
    una pausa en una grabación suele ser negra y silenciosa a la vez. Una que sea solo negra, o solo
    silenciosa, se escapa.
  * **Cambios de escena**: un capítulo en cada corte de la imagen. Una película tiene muchísimos, así que
    es el método más ruidoso: los capítulos son cortes arbitrarios, no secuencias, y la separación mínima
    hace la selección.
* **Separación mínima**: de 0,5 a 240 minutos, 2 minutos al principio. De varios lugares más cercanos
  entre sí que esa separación, BDStyler conserva el primero. El último capítulo tampoco es nunca más
  corto que la separación: un vídeo de 10 minutos con una separación de 2 minutos no recibe ningún
  capítulo después del minuto 8. Una detección nunca hace más de 999 capítulos: pasado ese número,
  BDStyler aumenta la separación.
* **Sensibilidad**: **Baja**, **Normal** o **Alta**. Cuanto más alta, más corto puede ser un fotograma
  negro o un silencio para contar, y menos oscuro o silencioso tiene que ser. **Normal** es el ajuste con
  el que se ha comprobado BDStyler.

Haz clic en **Detectar**. Una ventana muestra el avance mientras BDStyler lee todo el vídeo, y
**Cancelar** lo detiene: no cambia nada. Lleva tiempo. Para dos horas de vídeo 1080p, cuenta con unos 6 a
7 minutos, una extrapolación a partir de una medición sobre dos minutos de H.264 en cuatro núcleos de
procesador; un ordenador más lento, un vídeo 4K o HEVC tardan más. Una búsqueda solo de silencios solo
lee el sonido, y es mucho más rápida.

Cuando termina, la lista nueva **sustituye** a la antigua en un solo paso. El primer capítulo está en
`00:00:00.000`, y los capítulos se llaman «Capítulo 1», «Capítulo 2»… Un capítulo va donde **termina** el
fotograma negro o el silencio, ya que la secuencia empieza cuando se detiene. El mensaje bajo la tabla da
la cuenta, por ejemplo «3 capítulos detectados.» (el primero incluido). **Ctrl+Z** recupera la lista
anterior, con los nombres que habías escrito, que la lista nueva no conserva. Después trabaja con ella
como con cualquier lista: **Mover aquí** pone un capítulo en la imagen exacta, **Eliminar** quita uno, y
los nombres se pueden cambiar.

* Si un botón de un menú lleva a un capítulo que la lista nueva no tiene, el mensaje añade «hay botones que
  llevan al capítulo 12, el vídeo solo tiene 3». Entonces las comprobaciones detienen la compilación hasta
  que el título tenga suficientes capítulos o el botón lleve a otro sitio.
* Si no se encuentra nada, el mensaje dice «No se ha encontrado ningún corte: los capítulos no han
  cambiado. Prueba otro método, una sensibilidad mayor o una separación más corta.»
* **Detectar** necesita un vídeo analizado y que siga donde dice el proyecto. Si no, el botón está
  atenuado y su información emergente dice por qué (un hueco que todavía espera su vídeo, un vídeo sin
  analizar, un archivo sin vídeo); si el archivo ha desaparecido entretanto, el mensaje bajo la tabla lo
  dice al hacer clic.
* **Silencios** y **Negro y silencio** necesitan una pista de audio en el archivo.
* Un vídeo que **cambia a mitad**, en el tamaño de su imagen o en la disposición de su sonido (dos
  grabaciones unidas, una película en 5.1 y sus anuncios en estéreo), se lee hasta el final: lo que se
  encuentra antes y después del cambio se conserva, y un fotograma negro o un silencio que atraviesa el
  cambio cuenta una sola vez (igual que dos que están a menos de un segundo uno de otro). Se escapan dos
  cosas: un corte de la imagen justo en el instante en que cambia el tamaño, y un fotograma negro o un
  silencio que el cambio parte en dos trozos más cortos que la duración mínima de la sensibilidad
  ([guía avanzada](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle)).
* Ejecuta ffmpeg, así que ffmpeg debe estar instalado ([Instalar
  ffmpeg](02-installing.md#instalar-ffmpeg)). Una versión de ffmpeg a la que le falta el filtro de un
  método dice cuál en el mensaje («Este «ffmpeg» no puede hacer esta detección: le falta el filtro
  «scdet».»).
* Un fallo se muestra en rojo bajo la tabla. Cuando cita una ruta larga de un archivo, el mensaje se
  ajusta dentro de la pestaña, y al señalarlo se ve el texto entero.

Los ajustes se comprobaron con vídeos de prueba hechos para ello, no con una colección de grabaciones
reales. Un fotograma negro o un silencio de una fracción de segundo se escapa en **Normal** y puede
necesitar **Alta**; una grabación con bandas negras alrededor de la imagen, o con ruido, puede necesitar
otro nivel. **Baja** y **Alta** son puntos de partida. La imagen sobre la lista muestra cada capítulo:
mírala antes de seguir. La [guía
avanzada](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound)
(en inglés) da los valores de cada nivel.

En un vídeo **copiado sin recodificar**, cada capítulo pasa a la imagen clave más cercana, como en los
capítulos escritos a mano. Los capítulos detectados están al menos a 30 segundos unos de otros (la
**Separación mínima** más pequeña) y un vídeo que se puede copiar tiene una imagen clave al menos cada
segundo, así que en la práctica no caen en la misma. Los capítulos que escribes tú, o que añades con
**Añadir aquí**, pueden estar más cerca que eso: si dos caen en la misma imagen clave, BDStyler codifica
el vídeo en lugar de copiarlo.

### Pistas de audio

Un vídeo puede llevar varias pistas de sonido: idiomas, un comentario, una audiodescripción. La tabla las
enumera todas:

* **La casilla** al principio de una fila: desmárcala para dejar la pista fuera del disco. Siempre queda al
  menos una.
* **Pista** e **Idioma**: el idioma es un código de tres letras: `spa` (español), `eng` (inglés), `fre`
  (francés), `ger` (alemán), `ita` (italiano), `und` (indeterminado)… Los reproductores lo muestran en su
  menú de audio. Corrígelo si el archivo dice `und`.
* **Disco**: el número que tendrá la pista en el disco y en qué se convierte: **copiada** tal cual
  (una pista Dolby Digital que sigue las reglas), o **codificada** en Dolby Digital (AC-3), en 5.1 o en
  estéreo.
* Las flechas suben o bajan una pista: la primera pista es la que el reproductor reproduce por defecto, y
  los números son los que usan los botones «Elegir la pista de audio 2». Un botón también puede elegir un
  sonido por su [idioma](07-buttons.md#elegir-por-el-idioma): cada título reproduce entonces su primera pista
  en ese idioma.
* **Sonido de la pista seleccionada**, bajo la tabla: lo que hace el disco con el sonido de la pista que
  has seleccionado (ver más abajo).

Un vídeo sin sonido recibe una pista silenciosa: todo título Blu-ray debe tener una. Un disco contiene
como máximo 32 pistas de audio por título: las pistas marcadas a partir de la trigésima tercera se dejan
fuera.

#### El sonido de una pista: convertido, o el original

Por defecto BDStyler hace lo que siempre ha hecho: una pista Dolby Digital (AC-3) que sigue las reglas se
copia tal cual, y cualquier otro sonido (DTS, TrueHD, FLAC, AAC…) se **convierte a AC-3**, en 5.1 a partir
de seis canales y en estéreo por debajo. El ajuste **Tasa de bits AC-3** de la [ventana Compilar el
disco](09-making-the-disc.md#codificación) fija cuánto espacio ocupa esa conversión. Nada cambia en un
disco que ya hiciste.

La lista **Sonido de la pista seleccionada** tiene dos entradas:

* **Convertido a AC-3 si hace falta** (la opción por defecto): lo descrito arriba.
* **Sonido original (experimental)**: BDStyler conserva el sonido como lo tiene el archivo, cuando el
  formato Blu-ray lo permite:
  * una pista **DTS** (DTS, DTS-ES, DTS-HD High Resolution, DTS-HD Master Audio) se **copia** tal cual;
  * una pista **TrueHD** (Dolby Atmos incluido) se **copia** tal cual, con un **núcleo AC-3** que BDStyler
    fabrica a partir de ella y le añade: los reproductores y amplificadores que no leen el TrueHD reproducen
    ese núcleo;
  * otra pista **sin pérdida** (FLAC, ALAC, PCM) se escribe como **LPCM**, el sonido sin comprimir
    del Blu-ray, con los canales, la frecuencia de muestreo y la profundidad (16 o 24 bits) del archivo;
  * una pista Dolby Digital sigue copiada, como por defecto.

  Un sonido que el formato Blu-ray no puede llevar tal cual (mono, 44,1 kHz, E-AC-3, AAC, una pista LPCM
  7.1 a 24 bits, una pista DTS Express o DTS 96/24…) se convierte a AC-3 de todos modos. El motivo se
  escribe en naranja bajo la lista, y en la información emergente de la celda **Disco** de la pista.
  En un [disco en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental) (AVCHD, desde la 2.6.0), una
  pista DTS también se convierte a AC-3, y una pista sin pérdida se escribe como LPCM a 48 kHz como máximo.

**Esta opción es experimental.** Solo un reproductor Blu-ray ha reproducido un disco hecho con ella (un
Panasonic DP-UB150, con una pista DTS 5.1 y otra LPCM 5.1, con el sonido enviado a un televisor), y
ni siquiera se ha podido probar DTS-HD Master Audio donde se construye BDStyler; la copia del TrueHD no se
ha probado en ningún reproductor. Haz primero un **disco regrabable** o una carpeta, y reprodúcelo en tu propio reproductor antes de grabar un disco que quieras
conservar. Tres cosas que conviene saber:

* **Estas pistas ocupan mucho espacio.** Una pista DTS ocupa 1,5 Mbit/s, una pista LPCM 5.1 a 24 bits y
  48 kHz unos 7 Mbit/s, una pista DTS-HD Master Audio hasta 24,5 Mbit/s, y una pista TrueHD, con su núcleo,
  hasta unos 20,5 Mbit/s. Lo que ocupa el sonido, no lo tiene la imagen: la película se codifica a una tasa más
  baja, y BDStyler te avisa cuando la imagen cae por debajo del mínimo para un buen resultado. El espacio de una
  pista DTS-HD Master Audio o TrueHD se estima por arriba, así que el medidor de tamaño puede decir **no cabe**
  para un disco que sí cabría.
* **Un sonido copiado no se completa con silencio.** Un sonido codificado se corta o se completa hasta la
  duración de la película; una copia no se toca. Si el sonido es más corto que la imagen, se detiene
  antes del final.
* La columna **Disco** lo dice en pocas palabras, porque el panel es estrecho: *1 · DTS-HD MA* para
  una copia DTS, *3 · LPCM 5.1* para un sonido sin pérdida escrito como LPCM. Lo que la celda omite (la
  disposición de una pista DTS, la profundidad y la frecuencia de una pista LPCM) está en su **información
  emergente**: señala la celda.

La elección se hace pista por pista, y **Deshacer** la revierte como cualquier otro cambio. Se recuerda en
el proyecto, y **Volver a analizar** la conserva mientras las pistas del título sigan estando en el
archivo.

#### El volumen del disco

Desde la 1.3.0, la [ventana Compilar el disco](09-making-the-disc.md#codificación) tiene una casilla,
**Normalizar el volumen (EBU R128, -23 LUFS)**, desactivada por defecto. Marcada, todo sonido que
BDStyler **codifica** (las pistas convertidas de tus películas y la música de los menús) se lleva al mismo
nivel, -23 LUFS, el nivel que EBU R128 recomienda para un programa. **LUFS** es una unidad de sonoridad:
lo fuerte que parece un sonido, lo que no dice un medidor de picos. Lo que hace la casilla en la tabla de
pistas:

* Una pista que se **convierte** a AC-3 se normaliza como la música de los menús: no cambia nada para ella
  en la tabla.
* Una pista Dolby Digital (AC-3) que sigue las reglas se **copiaría** tal cual, y una copia no se puede
  ajustar: con la casilla marcada se **codifica de nuevo**, y su celda **Disco** dice el sonido en
  que se convierte («AC-3 5.1») donde decía «copiada». La información emergente de la celda dice por qué,
  y las comprobaciones nombran la pista, la tasa a la que se codifica y la pequeña pérdida de calidad.
* Un sonido que se **conserva tal cual** (el sonido original de una pista, experimental: una pista DTS o TrueHD, o
  una sin pérdida escrita como LPCM; una pista Dolby Digital que has elegido conservar) **nunca se toca**:
  se queda en el nivel de su archivo, así que el disco no es uniforme para él. La información emergente de
  su celda y las comprobaciones lo dicen.

Lo que BDStyler solo puede saber una vez medido un sonido (demasiado bajo, o con picos demasiado agudos
para llegar al nivel, o silencioso e imposible de medir) se dice **durante la compilación**, entre las
advertencias de su registro, no en las comprobaciones previas; un sonido que no se puede medir no recibe ninguna
ganancia, y una pista AC-3 que la casilla codifica de nuevo sigue codificada de nuevo.

El nivel se verificó con una medición por software, a unos 1 LU, y **todavía no se ha probado en un
reproductor**. [Detalles](../../advanced-guide/02-video-and-audio.md#loudness-normalization) (en inglés).

### Subtítulos

La tabla enumera los subtítulos que contiene el vídeo y los archivos de subtítulos que añades.

* **Añadir…** añade archivos de subtítulos: SRT, ASS, SSA (SubStation Alpha) y WebVTT, reconocidos por el
  final de su nombre (`.srt`, `.ass`, `.ssa`, `.vtt`, también en mayúsculas). Su idioma se adivina por el
  nombre: `pelicula.es.srt` está en español, `pelicula.en.vtt` en inglés. Compruébalo en la columna
  **Idioma**. De un archivo ASS o SSA, BDStyler conserva el texto, la cursiva, la negrita y el subrayado, y
  si una línea va arriba, en medio o abajo; los colores, las fuentes y las posiciones del archivo no se
  dibujan, y la compilación lo dice, salvo que marques **Conservar estilos (experimental)** para la pista
  (consulta más abajo). Las capas del archivo no se dibujan, salvo en un caso: una línea que repite una línea
  de una capa superior (mismo texto y mismos tiempos, la copia que da sombra a un texto) se muestra una sola
  vez. Un archivo WebVTT también conserva su texto, la cursiva, la negrita y el subrayado, y todas las líneas
  van abajo: sus ajustes `line`, `position` y `align` no se leen.
* **Quitar** quita el archivo de subtítulos seleccionado (las pistas propias del vídeo se desmarcan en su
  lugar).
* Las casillas, **Idioma**, **Disco** y las flechas funcionan como en las pistas de audio. Un disco
  contiene como máximo 32 pistas de subtítulos por título.
* **Al inicio**: una pista que se muestra desde el principio del título, por ejemplo los subtítulos en
  español de una película en inglés. Sin ella, el título empieza sin subtítulos, y el espectador los
  activa con el mando o con un botón de menú.

BDStyler dibuja el texto de los subtítulos como imágenes, la forma que necesitan los reproductores
Blu-ray. Su tamaño (pequeños, normales o grandes) y su color (blancos o amarillos) se eligen para todo el
disco en la ventana **Compilar el disco**, junto con su contorno, su margen, un fondo detrás de ellos
(experimental) y su fuente. La cursiva y la negrita se conservan, y una línea puede ir en la parte de
arriba de la imagen.

Una pista también puede tener un **aspecto propio** (desde la 1.5.0): selecciónala en la tabla, y bajo la
tabla **Ajustes de la pista seleccionada** tiene dos listas, **Color** y **Tamaño**, cuya primera entrada,
**Como el disco**, es lo que tiene toda pista hasta que se le da otra. Cada elección es un paso de
**Ctrl+Z**, y la columna **Disco** la indica bajo el número de la pista (*2 · renderizada / amarilla,
grande*). Sirve para una película con, por ejemplo, subtítulos amarillos para un idioma y blancos para otro.
Solo una pista que BDStyler dibuja a partir de un texto (un archivo de subtítulos, una pista de texto del
vídeo) puede tenerlo: una pista PGS copiada de un vídeo Blu-ray, y una pista de imágenes convertida de un
DVD o de una grabación de televisión (consulta más abajo), conservan las imágenes que tienen, y la lista lo
dice. El contorno, el margen, el fondo y la fuente siguen siendo los del disco. Como el resto del aspecto,
esto todavía no se ha probado en un reproductor.

Una pista que no va al compás de la imagen se puede mover en el tiempo (desde la 1.5.0): bajo el mismo
título, **Desfase** desplaza toda la pista, en milisegundos. Un número positivo retrasa los subtítulos, uno
negativo los adelanta; las flechas lo mueven de 100 en 100 ms y se puede escribir cualquier número entero,
hasta una hora en cada sentido. Vale para toda pista que va al disco, también una pista PGS copiada del
vídeo (se mueven sus pantallas, no se tocan sus imágenes). Lo que el desfase empuja antes del inicio del
vídeo o después de su final no se graba, y la compilación dice cuántas pantallas son: un subtítulo de texto
que solo está en parte antes del inicio empieza en el inicio, mientras que una pantalla PGS copiada que
empezaría antes se deja fuera entera. Una pantalla que el desfase deja con menos de 0,2 s dentro del vídeo
no se muestra, como ocurre con todo subtítulo. La columna **Disco** no lo indica (su información
emergente sí). Cada cambio es un paso de **Ctrl+Z**, y los cambios consecutivos de una misma pista forman
uno solo. El desfase todavía no se ha probado en un reproductor.

**Pista forzada (experimental, desde la 1.5.0).** Bajo el desfase, la casilla **Pista forzada
(experimental)** marca todos los subtítulos de la pista como subtítulos *forzados*, los que se deben mostrar
incluso cuando el espectador ha desactivado los subtítulos, como las líneas en un idioma extranjero de una
película. BDStyler la marca por ti cuando una pista de texto o de imágenes (DVD, grabación de televisión) del
vídeo está marcada como forzada, y cuando se añade un archivo de subtítulos cuyo nombre lleva la palabra
**forced** después del título (`pelicula.forced.es.srt`, `pelicula.es.forced.srt`,
`pelicula.forced.pt-BR.srt`: `The.Forced.Hand.es.srt` no es forzado, *Forced* forma parte de su título). No se
ofrece para una pista PGS copiada de un vídeo Blu-ray, que conserva los indicadores que tiene; el panel lo dice,
y la compilación también. Cada cambio es un paso de **Ctrl+Z**. **Ningún reproductor se ha probado con ella, y
BDStyler no sabe si alguno muestra una pista forzada con los subtítulos desactivados**: eso depende de la pista
de subtítulos que el reproductor mantenga seleccionada, que BDStyler no elige, y solo una pista elegida **Al
inicio** se muestra con seguridad ([Compatibilidad y límites](../../advanced-guide/10-compatibility-and-limits.md),
en inglés).

**Conservar los estilos de una pista ASS o SSA (experimental, desde la 1.5.0).** Bajo la casilla de forzada,
**Conservar estilos (experimental)** es para una pista de un archivo ASS o SSA, o de una pista ASS o SSA del
vídeo: se dibuja **con los colores y en los lugares que dice su guion** en lugar del aspecto del disco. Se
conserva: el color de cada estilo y de cada etiqueta de color del texto (funcionan varios colores en una
línea), la alineación, los márgenes y los puntos `\pos`, llevados del tamaño de la imagen del guion a la
imagen del disco (1920 × 1080 o 1280 × 720); un texto nunca queda más cerca de un borde que los márgenes del
disco (la zona segura de los títulos y, con un fondo, su relleno). Las letras son opacas, el contorno sigue
siendo negro (así que las letras negras o muy oscuras se pierden en él), y la lista **Color** queda
desactivada para la pista, con una frase que dice por qué (su lista **Tamaño** sigue contando). No se
conservan: la transparencia, los colores del contorno y de la sombra, las fuentes y los tamaños, los
movimientos, los fundidos, el karaoke, los dibujos, la rotación y el escalado. Una línea arriba y otra abajo
mostradas a la vez se dibujan como una sola imagen; las líneas de una misma alineación que el guion separa de
verdad se dibujan una sobre otra si coinciden (un reproductor de ASS las separaría). La compilación dice lo
que se conserva y lo que no, una vez por película; una pista que no es ASS ni SSA no tiene nada que conservar
(la casilla está desactivada). Cada cambio es un paso de **Ctrl+Z**. **Ningún reproductor se ha probado con
ello** (las imágenes usan una paleta propia para cada pantalla, hasta 254 colores), y una pista que no lo pide
se escribe como antes
([guía avanzada, Subtítulos](../../advanced-guide/03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental),
en inglés).

**Subtítulos de imágenes de DVD y de grabaciones de televisión (experimental, desde la 1.5.0).** Un vídeo
que viene de un DVD (sus subtítulos son imágenes, el *VobSub* de los archivos Matroska y de los archivos DVD)
o de una grabación de televisión (los subtítulos *DVB*) tiene pistas que BDStyler **convierte al formato
Blu-ray** al compilar el disco: se marcan como las demás, y la columna **Disco** dice *3 ·
convertida*. Las imágenes se escalan a la imagen del vídeo, así que se quedan donde estaban, y conservan los
colores que tienen. Esto es **experimental**: ningún reproductor ha reproducido una pista así (unas imágenes
ampliadas desde 480 o 576 líneas, con varios colores cada una, son más grandes que las imágenes de un texto), y
la conversión de BDStyler se probó con flujos hechos por los codificadores de ffmpeg, **no con DVD ni
grabaciones reales**, que pueden diferir (subimágenes forzadas, varias regiones, subimágenes sin final). La
compilación lee el vídeo una vez más para ellas, lo que tarda más en un archivo grande.
[Detalles](../../advanced-guide/03-subtitles.md#picture-subtitles-dvd-dvb) (en inglés).

Algunos subtítulos no pueden ir al disco: los subtítulos XSUB de los archivos DivX, cualquier otro formato de
imagen, un archivo que no es un archivo de subtítulos (SRT, ASS, SSA o WebVTT) y los subtítulos Blu-ray hechos
para otro tamaño de imagen. La tabla los marca como **ignorada**, y su información emergente dice por qué.

## Conviene saber

* **Tamaño de la imagen**: cada título está en Full HD, 1920 × 1080, salvo que elijas un disco **720p** con
  **Formato de vídeo** en la ventana **Compilar el disco** (1280 × 720, ver más abajo). Un vídeo más
  pequeño se amplía, uno más grande (4K) se reduce, y un vídeo que no tiene la forma 16:9 recibe bandas
  negras, sin deformarse.
* **Fotogramas por segundo**: un disco de BDStyler tiene una sola velocidad de imagen para todos sus
  títulos, 23,976 imágenes por segundo (la cadencia del cine), salvo que elijas 25 o 29,97 con
  **Fotogramas** en la ventana **Compilar el disco** ([Crear el disco](09-making-the-disc.md#codificación)),
  que también sugiere la velocidad que conviene a tus vídeos. Una excepción: un vídeo 1080p a 50 o 59,94
  cuya copia se fuerza en un Blu-ray, fuera de la norma, conserva su propia velocidad (ver [Reproducción](#reproducción)).
  En un disco **720p** las velocidades son
  23,976, 50 y 59,94 (ver más abajo). Los vídeos grabados a otra velocidad (la mayoría de los teléfonos y
  cámaras graban a 25, 30, 50 o 60 imágenes por segundo) se convierten: se repiten o se saltan imágenes, lo
  que puede hacer que algunos movimientos se vean un poco entrecortados. La velocidad no cambia, y el
  sonido, los capítulos y los subtítulos se quedan en su sitio. Las comprobaciones de la ventana lo
  indican para cada título, con lo que se pierde (por ejemplo «imágenes suprimidas a razón de 1 por
  segundo (una de cada 24)» para un vídeo a 25 imágenes por segundo en un disco a 23,976), y el informe
  del título también (**Fotogramas: …**, justo bajo la línea del vídeo). Un vídeo exactamente al doble de
  la velocidad del disco (50 en un disco a 25, 60 en un disco a 29,97) pierde simplemente una imagen de
  cada dos, de forma regular (si su análisis lo hizo una versión anterior a la 1.3.0, las comprobaciones
  dicen en cambio que la elección queda en manos del conversor y puede ser desigual, y te piden usar
  **Volver a analizar**). La [guía avanzada](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc)
  (en inglés) da los detalles.
* **Discos 720p (experimental)**: **Formato de vídeo** en la ventana **Compilar el disco**
  ([Crear el disco](09-making-the-disc.md#codificación)) puede hacer que el disco sea de 1280 × 720,
  progresivo, a 23,976, 50 o 59,94 imágenes por segundo. **Un reproductor ha reproducido un disco así solo en parte, a 50 imágenes por segundo únicamente** (el disco
  arrancó y la película se reprodujo con sus subtítulos, nada más se comprobó); 23,976 y 59,94 **todavía no se han
  probado en un reproductor**: quédate con 1080 para un disco del que dependes. Tus vídeos se escalan a 1280 × 720, y un
  vídeo a 25 o 29,97 pasa a 50 o 59,94 con cada imagen mostrada dos veces, de modo que no se descarta
  nada. En un disco así no hay 1080i nativo, y un vídeo solo se puede copiar sin recodificar si ya es de
  1280 × 720, progresivo, a la velocidad del disco ([Copiar sin recodificar](#reproducción), también
  experimental). Elegir el formato también convierte los **menús** (consulta [Los menús](06-menus.md)).
  La [guía avanzada](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) (en inglés) da los
  detalles.
* **Vídeos entrelazados** (videocámaras antiguas, grabaciones de televisión): se desentrelazan al
  convertirse, cuando el análisis los reconoce; la opción **Desentrelazado** del título
  ([arriba](#reproducción)) puede desactivarlo o forzarlo. Un proyecto hecho antes de BDStyler 1.3.0 que
  contiene un vídeo así sale ahora de otra forma (sin las rayas): elige **No desentrelazar** para recuperar
  la imagen antigua. La [guía avanzada](../../advanced-guide/02-video-and-audio.md#interlaced-videos) (en
  inglés) da los detalles.
* **Calidad**: la conversión conserva lo mejor posible la calidad del vídeo; no puede añadirla.

Siguiente: [Los menús](06-menus.md).
