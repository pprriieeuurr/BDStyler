# 4. La ventana

![La ventana de BDStyler: la cinta arriba, los menús y los títulos a la izquierda, un menú en edición en el centro y las propiedades del botón seleccionado a la derecha](../../images/main-window.png)

De arriba abajo y de izquierda a derecha, la ventana contiene:

1. el **encabezado**, en el color principal: guardar, deshacer y rehacer, el nombre del proyecto y si
   está guardado, y el cuadro **Buscar un comando**;
2. la **cinta**: pestañas de comandos, agrupados por tarea;
3. el panel **Menús y títulos**, a la izquierda;
4. el **editor**, en el centro: el menú en el que trabajas, tal como lo mostrará el televisor;
5. el panel **Propiedades** o **Título**, a la derecha;
6. la **barra de estado**, abajo: mensajes, los botones de edición y de simulación, y el zoom.

## El encabezado

* **Guardar** (el icono del disquete, **Ctrl+S**), **Deshacer** (**Ctrl+Z**) y **Rehacer** (**Ctrl+Y**;
  **Ctrl+Mayús+Z** en Linux).
* El nombre del proyecto, seguido de una indicación de cambios sin guardar.
* **Buscar un comando** (**Alt+Q**): escribe unas letras de lo que quieres hacer («grabar», «paleta»,
  «cuadrícula») y pulsa **Intro**. Así se encuentra cualquier comando de la cinta.

## La cinta

La cinta tiene ocho pestañas. Cuando la ventana es estrecha, un grupo se pliega en un solo botón que lo
abre. **Ctrl+F1** oculta la cinta para dejar más sitio al menú; vuelve a pulsarlo para recuperarla. El
cambio de pestaña está animado, salvo que tu sistema desactive las animaciones.

### Archivo

**Archivo** abre la **vista Archivo**, que ocupa toda la ventana (pulsa **Esc**, o haz clic en **Volver
al proyecto**, para volver). Sus páginas:

* **Inicio**: las plantillas, para empezar un proyecto con un clic, y tus proyectos recientes.
* **Nuevo**: todas las plantillas, con lo que contienen y sus combinaciones de colores; **Crear el
  proyecto** lo crea. **Importar una plantilla…** añade una plantilla que alguien te ha dado (un archivo
  `.bdtemplate`).
* **Abrir**: tus proyectos recientes (diez como máximo) y **Abrir un proyecto…**.
* **Información**: el proyecto de un vistazo: su **Ubicación**, su **Estado**, su **Tipo de disco**, su
  **Nombre del volumen**, su número de **Menús** y de **Títulos**, y **Abrir la carpeta del proyecto**.
* **Ayuda**: los enlaces de ayuda, como en la pestaña **Ayuda**.

A la izquierda, bajo las páginas, están los comandos **Guardar**, **Guardar como**, **Guardar como
plantilla**, **Compilar el disco**, **Grabar una imagen ISO**, **Diagnosticar un disco**, **Preferencias**
y **Salir**.

### Inicio

Los comandos de todos los días:

| Grupo | Comandos |
|---|---|
| **Portapapeles** | **Pegar**, **Cortar**, **Copiar**, **Duplicar** |
| **Menús** | **Nuevo menú**, **Renombrar**, **Eliminar**, **Menú principal** (convierte el menú abierto en el menú principal) |
| **Insertar** | **Texto**, **Imagen**, **Forma** (con la lista de formas), **Botón** |
| **Organizar** | **Alinear** (una lista de alineaciones), **Traer al frente**, **Enviar al fondo**, **Traer adelante**, **Enviar atrás** |
| **Edición** | **Seleccionar todo**, **Eliminar** |
| **Vídeos** | **Añadir vídeos** |
| **Disco** | **Compilar** |

### Insertar

**Elementos** (**Texto**, **Imagen**, **Forma**, **Botón**), **Menús** (**Nuevo menú**) y **Vídeos**
(**Añadir vídeos**): todo lo que añade algo al proyecto.

### Diseño

| Grupo | Comandos |
|---|---|
| **Fondo** | **Color de fondo**, **Imagen de fondo** |
| **Colores** | **Paleta de colores**: cambiar un color en todas partes, o pasar a otra combinación de colores de la plantilla |
| **Navegación** | **Navegación automática**: calcula a qué botón llevan las flechas del mando a distancia |
| **Menú** | **Renombrar**, **Eliminar**, **Menú principal** |

### Títulos

| Grupo | Comandos |
|---|---|
| **Vídeos** | **Añadir vídeos**, **Quitar los huecos vacíos** (los títulos todavía sin vídeo y los botones que llevan a ellos) |
| **Título seleccionado** | **Elegir el vídeo**, **Volver a analizar**, **Informe de análisis**, **Renombrar**, **Eliminar** |

### Disco

| Grupo | Comandos |
|---|---|
| **Creación** | **Compilar** (**Ctrl+Mayús+B**), **Grabar** |
| **Comprobación** | **Diagnosticar** |
| **Ajustes** | **Preferencias** |

### Ver

| Grupo | Comandos |
|---|---|
| **Modos** | **Edición**, **Simulación** (**F5**) |
| **Mostrar** | **Cuadrícula** (**Ctrl+'**), **Magnetismo**, **Zonas seguras**, **Enlaces de navegación**, **Números de los botones** |
| **Estado de los botones** | **Normal**, **Seleccionado**, **Activado**: muestra todos los botones del menú en ese estado |
| **Zoom** | **Ajustar** (**Ctrl+0**), **Acercar**, **Alejar**, **100 %** (**Ctrl+1**) |
| **Paneles** | **Menús y títulos**, **Propiedades**, **Contraer la cinta** (**Ctrl+F1**) |
| **Interfaz** | **Color principal**, **Interfaz clásica (legacy)** |

### Ayuda

**Documentación** (**F1** en Windows y Linux), **Última versión**, **Informar de un problema**, **Carpeta
del registro**, **Acerca de BDStyler** y **Acerca de Qt**. Consulta [Cuando algo va
mal](11-troubleshooting.md#obtener-ayuda).

## El panel de menús y títulos

A la izquierda aparecen primero los **menús**, en imágenes numeradas: haz clic en uno para abrirlo en el
editor. El menú principal lleva una ★ delante de su nombre. Debajo, los **títulos**: cada uno con su
símbolo (✓, ↻, ✗, ? u ○, explicados en [Vídeos y títulos](05-videos-and-titles.md#el-análisis-de-un-vídeo)),
su duración y su número de capítulos. Haz clic en un título para ver el panel **Título** a la derecha; haz
doble clic en un hueco (un título sin vídeo) para elegir su vídeo.

## El editor

El menú se muestra al tamaño de un menú Blu-ray, 1920 × 1080 píxeles, reducido o ampliado para caber en
la ventana: el zoom cambia la vista, nunca el menú. Haz clic en un elemento para seleccionarlo;
**Ctrl**+clic selecciona varios; arrastra sobre una parte vacía del menú para seleccionar todo lo que
quede dentro de un rectángulo. Un clic derecho abre los comandos que se aplican a lo que hay bajo el
ratón. [Los menús](06-menus.md) explican todo lo que puedes hacer aquí.

## El panel derecho

* **Propiedades**, cuando el editor está activo: las propiedades del elemento seleccionado (un texto,
  una imagen, una forma, un botón), o del propio menú cuando no hay nada seleccionado.
* **Título**, cuando hay un título seleccionado en el panel izquierdo.

## La barra de estado

A la izquierda, mensajes: lo que acaba de hacer un comando, lo que hace la simulación. A la derecha: los
botones **Edición** y **Simulación** y, después, el zoom: **−**, un control deslizante, **+** y el botón
que ajusta el menú a la ventana.

## La interfaz clásica

![La interfaz clásica con el mismo proyecto: una barra de menús, barras de herramientas, el árbol del proyecto a la izquierda, el menú en una pestaña y las propiedades a la derecha](../../images/legacy-window.png)

BDStyler también ofrece la ventana de sus versiones anteriores: una barra de menús, barras de
herramientas y paneles laterales (el árbol del proyecto, las propiedades, el título). Elígela con **Ver ›
Interfaz clásica (legacy)**, o en **Archivo › Preferencias**; vuelve con **Ver › Interfaz moderna**. El
cambio es inmediato: el proyecto sigue abierto con sus cambios sin guardar y su historial de deshacer.

Cada comando existe en las dos interfaces. En la clásica:

| Menú | Contiene |
|---|---|
| **Archivo** | **Nuevo proyecto…**, **Abrir…**, **Proyectos recientes**, **Guardar**, **Guardar como…**, **Guardar como plantilla…**, **Compilar el disco…**, **Diagnosticar un disco…**, **Grabar una imagen ISO…**, **Salir** |
| **Edición** | **Deshacer**, **Rehacer**, **Cortar**, **Copiar**, **Pegar**, **Duplicar**, **Eliminar**, **Seleccionar todo**, **Alinear**, los cuatro comandos de apilamiento, **Preferencias…** |
| **Menú** | **Nuevo menú**, **Renombrar el menú…**, **Eliminar el menú**, **Establecer como menú principal**, **Añadir** (texto, imagen, forma, botón), **Fondo** (color, imagen), **Paleta de colores…**, **Navegación automática de los botones** |
| **Títulos** | **Añadir vídeos…**, **Quitar los huecos vacíos** |
| **Ver** | el zoom, **Cuadrícula**, **Magnetismo**, **Zonas seguras**, **Enlaces de navegación**, **Números de los botones**, los tres estados de los botones, **Modo simulación (mando a distancia)**, los paneles, **Interfaz moderna** |
| **Ayuda** | **Documentación en línea**, **Última versión en línea**, **Informar de un problema…**, **Abrir la carpeta del registro**, **Acerca de BDStyler**, **Acerca de Qt** |

Los comandos de un título (elegir su vídeo, volver a analizarlo, renombrarlo, eliminarlo) están en el menú
que se abre con un clic derecho sobre el título en el árbol del proyecto.

La [referencia de comandos](../../reference/commands.md) (en inglés) enumera cada comando con su lugar en
las dos interfaces y su atajo.

Siguiente: [Vídeos y títulos](05-videos-and-titles.md).
