# 3. Tu primer disco, paso a paso

Este capítulo crea un disco completo de una sola vez: una película con un menú principal y un menú de seis
capítulos, a partir de la plantilla **Película**. Cuenta con unos minutos de trabajo, más el tiempo que
BDStyler necesita para convertir el vídeo (más o menos lo que dura el vídeo, a menudo más) y para grabar
el disco (unos minutos para un disco pequeño, una hora o más para un disco lleno). Los capítulos
siguientes detallan cada paso.

## Antes de empezar

* [Instala BDStyler y ffmpeg](02-installing.md), y comprueba ffmpeg en **Archivo › Preferencias**.
* Pon tu vídeo en una carpeta propia, por ejemplo `Documentos\Nuestra película\pelicula.mp4`. El
  proyecto también se guardará ahí: un proyecto guardado junto a sus vídeos se puede mover o copiar con
  ellos, a otro disco o a otro ordenador.

## 1. Parte de una plantilla

Inicia BDStyler. Su [vista Archivo](04-the-window.md#la-vista-archivo) se abre en la página **Inicio**, que
muestra las primeras plantillas y tus proyectos recientes.

![La página Nuevo de la vista Archivo: el proyecto vacío y las quince plantillas, una de ellas seleccionada con sus tres combinaciones de colores](../../images/es/start-page.webp)

* Haz clic en **Película** en la página **Inicio**: el proyecto se crea al momento, con los colores
  habituales de la plantilla.
* O haz clic en **Todas las plantillas** para abrir la página **Nuevo**: muestra cada plantilla con lo que
  contiene y sus **combinaciones de colores** (tres por plantilla). Elige una y haz clic en **Crear el
  proyecto**.

Ahora la ventana muestra el proyecto. A la izquierda, el **panel de menús y títulos** muestra en miniatura
los dos menús de la plantilla (**Menú principal** y **Capítulos**) y, debajo, su título, **Película**, que
todavía no tiene vídeo: pone **(por elegir)** y es un **hueco**, que espera uno. En el centro, el menú
principal está abierto en el editor.

## 2. Añade tu vídeo

Como prefieras:

* haz clic en **Añadir vídeos** en la barra de herramientas y elige tu archivo;
* arrastra el archivo de vídeo desde tu gestor de archivos y suéltalo en la ventana;
* haz doble clic en el hueco **Película** del panel izquierdo y elige el archivo.

BDStyler **analiza** el vídeo enseguida: su duración, su imagen, sus pistas de sonido, sus subtítulos y
sus capítulos. Después, el título muestra un punto de color en el panel izquierdo, y el resultado con
palabras en la pestaña **Título**, a la derecha:

| Punto | Con palabras | Significado |
|---|---|---|
| gris | ○ **vídeo por elegir** | un hueco que todavía espera su vídeo (ámbar para el próximo que toca llenar) |
| verde | ✓ **conforme** | el vídeo puede ir al disco tal cual |
| ámbar | ↻ **por convertir** | el vídeo se convertirá al formato Blu-ray al crear el disco (el caso habitual: no hay nada que hacer) |
| ámbar | ⚠ **copia forzada** | el vídeo se copia aunque no pasa las comprobaciones de una copia, porque has marcado **Forzar copia** (consulta [Vídeos y títulos](05-videos-and-titles.md#reproducción)) |
| rojo | ✗ **ninguna pista de vídeo** | el archivo no contiene ninguna imagen que BDStyler pueda usar: consulta [Cuando algo va mal](11-troubleshooting.md#un-vídeo-no-tiene-pista-de-vídeo) |
| rojo | ✗ **copia forzada imposible** | el disco no puede aceptar ese vídeo tal cual, la compilación se detendría (consulta [Vídeos y títulos](05-videos-and-titles.md#reproducción)) |
| gris | ? **sin analizar** | ffprobe no ha podido leer el archivo, o no se encuentra ffmpeg: consulta [Cuando algo va mal](11-troubleshooting.md#un-vídeo-no-está-analizado) |

El menú **Capítulos** de la plantilla tiene seis botones de capítulos. Si tu vídeo no tiene capítulos
propios, BDStyler crea seis, repartidos por igual a lo largo de su duración, para que cada botón lleve a
algún sitio. En el paso 5 los colocarás mejor.

## 3. Guarda el proyecto

Pulsa **Ctrl+S** (o haz clic en el icono del disquete, arriba en la ventana). Elige la carpeta de tu vídeo
y un nombre, como `Nuestra película.bdstyler`. A partir de ahora, **Ctrl+S** guarda con una sola tecla.
Debajo del nombre del proyecto, arriba, **Guardado** o **Cambios sin guardar** indica si todo está
guardado.

> [!TIP]
> Si BDStyler o el ordenador se detienen antes de que hayas guardado, BDStyler te devuelve tu trabajo la
> próxima vez que lo inicies: guarda una copia de los cambios sin guardar cada minuto.

## 4. Escribe tus propios textos

El menú principal muestra **TÍTULO DE LA PELÍCULA** y **Lema, año o director**.

1. Haz doble clic en **TÍTULO DE LA PELÍCULA**: a la derecha, la pestaña **Propiedades** muestra el texto,
   con el cursor en el campo **Contenido**. Escribe el título de tu película.
2. Haz lo mismo con la línea de debajo, o bórrala: haz clic en ella una vez y pulsa **Supr**.
3. Para mover un elemento, arrástralo con el ratón; para cambiar su tamaño, arrastra uno de los cuadritos
   que lo rodean.

Todo se puede deshacer: **Ctrl+Z** deshace, **Ctrl+Y** rehace (**Ctrl+Mayús+Z** en Linux y en un Mac), tantos pasos
atrás como quieras.

Si quieres, pon una foto de fondo en el menú: haz clic en la fila **Fondo**, al pie de las
[capas](06-menus.md#capas), elige **Imagen fija** como **Tipo** y busca una imagen (JPEG o PNG) con el
botón **…**. Llena el menú; [Los menús](06-menus.md#el-fondo) explican las demás opciones.

## 5. Coloca los capítulos

Haz clic en el título **Película** del panel izquierdo: el panel derecho muestra la pestaña **Título**.

![La pestaña Título de un vídeo: lo que viene después, sus capítulos y sus pistas de audio y de subtítulos con lo que será cada una en el disco](../../images/es/title-panel.webp)

En **Capítulos**, cada fila es un capítulo con su instante de inicio (horas, minutos, segundos y
milisegundos, como `00:12:30.000`). Haz clic en un instante para cambiarlo. Los seis botones del menú
**Capítulos** llevan a los capítulos 1 a 6, en orden.

Los nombres de los botones no vienen de los capítulos: abre el menú **Capítulos** (haz clic en él en el
panel izquierdo), haz doble clic en un botón y escribe su nueva etiqueta, como «La ceremonia» en lugar de
«Capítulo 2».

## 6. Prueba el disco

Pulsa **F5** (o haz clic en **Simulación**, arriba en la ventana): ahora el editor se comporta como un
reproductor. El teclado es el mando a distancia:

| Tecla | Tecla del mando |
|---|---|
| ↑ ↓ ← → | las flechas: pasar de un botón a otro |
| Intro | OK: validar el botón resaltado |
| Inicio | Top Menu: volver al menú principal |
| AvPág / RePág | capítulo siguiente / anterior, durante un título |
| Fin | saltar al final del título |

El vídeo en sí no se muestra: el editor indica qué título y qué capítulo se estarían reproduciendo, y la
barra de estado dice lo que ha hecho cada tecla. Comprueba que **Reproducir** inicia la película, que
**Capítulos** muestra el menú de capítulos, que cada botón de capítulo inicia el capítulo correcto y que
**Volver** vuelve. Pulsa **F5** otra vez para volver a la edición. [Probar el
disco](08-trying-the-disc.md) cuenta más.

## 7. Crea el disco

Haz clic en **Compilar** en la barra de herramientas (o pulsa **Ctrl+Mayús+B**). Se abre la ventana
**Compilar el disco**:

![La ventana Compilar el disco una vez escrito el disco: las comprobaciones, el registro y los botones que abren la carpeta, diagnostican o graban el disco](../../images/es/compile-dialog.webp)

* **Carpeta del disco** e **Imagen ISO**: BDStyler las propone junto al proyecto. Deja marcada **Crear
  también una imagen ISO (UDF 2.50, releída y verificada)**: es la imagen que se graba.
* **Disco**: **BD-25** para un disco de 25 GB, el más común; **BD-50** para 50 GB. Deja aquí **BD-25**.
  (Desde la 2.6.0, la lista también tiene **DVD-5 AVCHD** y **DVD-9 AVCHD**, para crear el disco en un DVD,
  como experimento: [Discos AVCHD en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental).)
* **Vídeo**: deja **Calidad estándar (CRF 19)**.
* **Comprobaciones**: lee esta lista. Una línea marcada con ✗, en rojo, bloquea el disco y dice por qué;
  ⚠ es una advertencia que conviene leer, ✓ una buena noticia.
  [Crear el disco](09-making-the-disc.md#las-comprobaciones) explica cada caso. Con esta plantilla, dos
  líneas ⚠ dicen que los menús emergentes y las imágenes de los vídeos en los botones son experimentales:
  es lo esperado y no hay nada que corregir.

Haz clic en **Compilar**. La barra muestra el avance, el paso en curso, el tiempo transcurrido y el tiempo
restante. Mientras tanto puedes seguir usando tu ordenador. **Cancelar la compilación** lo detiene todo y
borra lo que se haya escrito.

Cuando la ventana indica **Terminado.**, el disco existe en tu disco duro y aparecen tres botones:

* **Diagnosticar el disco** vuelve a leer el disco con comprobaciones independientes de cómo se escribió.
  Úsalo: tarda un minuto y detecta los problemas antes de grabar. Esta ventana se cierra entonces.
* **Abrir la carpeta** muestra la carpeta del disco.
* **Grabar el disco…** abre la ventana de grabación con la imagen ISO.

## 8. Graba

1. Pon un **BD-R** virgen o un **BD-RE** en la grabadora (consulta [qué disco
   comprar](10-burning.md#qué-disco-comprar)).
2. Haz clic en **Grabar el disco…**. Después de un diagnóstico, usa en su lugar **Archivo › Grabar una
   imagen ISO** y elige la imagen ISO que acabas de crear. La ventana encuentra sola la grabadora y el
   disco; si no muestra nada, espera unos segundos o haz clic en **Actualizar**.
3. Deja **Velocidad: Automática**, **Copias: 1**, **Comprobar el disco después de la grabación** y
   **Expulsar el disco al final**.
4. Haz clic en **Grabar**.

![La ventana Grabar el disco durante la escritura: la grabadora y su BD-R virgen, la velocidad, la comprobación y la expulsión, el avance y el registro](../../images/es/burn-dialog.webp)

El primer megabyte puede tardar medio minuto, mientras la grabadora ajusta su láser. Después, BDStyler
escribe el disco, lo cierra, lo vuelve a leer entero para compararlo con la imagen y lo expulsa. **No
desconectes la grabadora ni dejes que el ordenador entre en suspensión** durante la grabación: un BD-R
cuya escritura se ha interrumpido se pierde.

Más adelante, para grabar el mismo disco para tus amigos, pon en **Copias** el número de discos que
quieras ([Grabar varias copias](10-burning.md#grabar-varias-copias)); para volver a mirar un disco que
se grabó antes, haz clic en **Comprobar un disco** ([Comprobar un disco](10-burning.md#comprobar-un-disco)).

## 9. Míralo

Pon el disco en tu reproductor Blu-ray. El menú principal debería aparecer solo. Prueba cada botón, los
capítulos y la tecla **Top Menu** durante la película.

¿Algo no funciona como esperabas? [Cuando algo va mal](11-troubleshooting.md) enumera las causas
habituales, y tu opinión ayuda mucho a BDStyler: hasta ahora solo dos reproductores han leído sus discos.

Siguiente: [La ventana](04-the-window.md), para recorrer todo lo que ofrece la interfaz.
