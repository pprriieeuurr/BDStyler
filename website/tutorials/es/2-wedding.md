+++
title = "Un disco de boda"
summary = "Cuatro vídeos para ver de uno en uno o seguidos, vuestra foto detrás del menú y vuestros nombres en él."
goal = "El día entero en cuatro partes, para ver de una en una o seguidas, un menú con vuestros nombres y vuestra foto, y copias para la familia."
minutes = 20
needs = [
    "BDStyler, [instalado](page:download) con ffmpeg",
    "Los vídeos del día",
    "Una foto del día",
    "Discos vírgenes y una grabadora de Blu-ray, solo para los dos últimos pasos",
]
cover = "wedding"
+++

Emma y Pablo se casaron el 13 de junio de 2026. Sus cuatro vídeos duran 2 horas y 40 minutos: con esa duración ya hay que vigilar un poco el tamaño, y este tutorial enseña cómo. Si nunca has hecho un disco, empieza por [Tu primer disco](tutorial:first-disc).

## 1. Numera los vídeos en orden

Copia los vídeos y la foto en una carpeta de tu ordenador, no en una memoria USB. Después pon un número delante del nombre de cada vídeo: `1 - Ceremonia`, `2 - Cóctel`, `3 - Banquete`, `4 - Fiesta`. BDStyler añade los vídeos por orden de nombre, y así cada uno va solo a su hueco.

## 2. Elige la plantilla Boda

Haz clic en **Todas las plantillas** (si hay un proyecto abierto, haz clic antes en **Archivo**), elige **Boda** y, después, una de sus tres combinaciones de colores. Este tutorial usa **Rosa empolvado**. Haz clic en **Crear el proyecto**.

## 3. Añade los cuatro vídeos a la vez

Haz clic en **Añadir vídeos**, en la barra de herramientas, selecciona los cuatro archivos y ábrelos.

![Los cuatro vídeos han llenado los cuatro huecos de la plantilla](wedding-titles)

Cada uno ha ocupado su hueco, y los botones del menú ya llevan a ellos. ¿Tienes menos de cuatro vídeos? Haz clic en **Quitar los huecos vacíos**, el botón pequeño con un signo menos que hay encima de la lista. ¿Tienes más? Los que sobran se añaden al final, y necesitarán un botón: [Una temporada entera](tutorial:series) enseña cómo se hace.

Guarda el proyecto con **Ctrl+S**, junto a los vídeos.

## 4. Escribe los nombres y la fecha

Haz doble clic en los nombres del menú y, a la derecha, escribe los vuestros en **Contenido**. Haz lo mismo con la fecha. Los botones se cambian igual: su texto es su **Etiqueta**.

## 5. Pon la foto detrás de los textos

La foto podría ser el fondo del menú, pero taparía los colores de la plantilla. Es mejor extenderla sobre todo el menú, casi transparente: los colores se ven a través de ella, y los nombres se siguen leyendo bien.

1. Haz clic en **Imagen**, en la barra de herramientas, y elige la foto.
2. En la pestaña **Propiedades**, escribe su posición y su tamaño: **X** 0, **Y** 0, ancho 1920, alto 1080.
3. En **Ajuste**, elige **Rellenar (recortar)**: la foto cubre todo el menú sin deformarse.
4. En la pestaña **Estilo**, baja la **Opacidad** hasta un 30 % más o menos.
5. Haz clic en **Al fondo**, en la barra de herramientas: la foto pasa detrás de todo lo demás. Si la barra de herramientas muestra iconos sin nombre, deja el puntero un momento sobre uno para leer qué hace.
6. Marca **Bloqueado**, en la pestaña **Propiedades**. Ahora puedes hacer clic en los textos sin mover la foto.

![La foto detrás de los nombres, con una opacidad del 30 %](wedding-photo)

## 6. Mira cómo «Reproducir todo» enlaza el día

Haz clic en **Reproducir todo**, en el menú. En la pestaña **Propiedades**, en **Acciones al validar**, su acción es **Reproducir títulos seguidos**, y la lista **Títulos que se reproducen seguidos** contiene las cuatro partes, numeradas en el orden en que se reproducen: la ceremonia, el cóctel, el banquete y la fiesta. La plantilla ya lo ha preparado así. Desmarca una parte para dejarla fuera, o cambia el orden con las flechas.

Una parte elegida con su propio botón se reproduce sola, y después vuelve el menú: es lo que dice **Al final**, en la pestaña **Título** de cada vídeo.

![«Reproducir todo» y los títulos que reproduce, en su orden](wedding-play-all)

Pruébalo: pulsa **F5** y luego **Intro**, con **Reproducir todo** resaltado. Pulsa **Fin** para saltar al final de cada parte y mira qué viene después. **F5** detiene la simulación. Todavía no se ha probado esta acción en ningún reproductor de salón: compruébala en el tuyo en el paso 8.

## 7. Haz que quepa en un disco

Mira el medidor que hay arriba en la ventana. Con 2 horas y 40 minutos está en rojo: cuenta todo el espacio que los vídeos podrían llegar a ocupar.

Haz clic en él y elige **Ajustado al disco**. BDStyler calcula entonces la calidad que llena el disco sin pasarse. En un disco de 25 GB, 2 horas y 40 minutos de vídeo se siguen viendo muy bien.

> [!NOTE]
> El medidor pasa entonces a ámbar: el disco quedará casi lleno. Con BDStyler todavía no se ha grabado ningún disco tan lleno, razón de más para grabar primero uno solo.

## 8. Crea el disco y graba uno

1. Haz clic en **Compilar**, lee las **Comprobaciones** y haz clic en el botón azul **Compilar**. Tardará más o menos lo que duran los vídeos, a menudo más.
2. Cuando termine, haz clic en **Diagnosticar el disco**. Lee el resultado y cierra esa ventana.
3. Haz clic en **Grabar**, arriba en la ventana, luego en **Grabar una imagen ISO**, y elige la imagen que BDStyler acaba de crear, junto a tu proyecto.
4. Graba un solo disco y pruébalo en el reproductor del salón: cada botón, y **Reproducir todo** de una parte a la siguiente.

> [!TIP]
> Graba ese primer disco en un BD-RE, que se puede borrar. [Grabar sin tirar discos](tutorial:test-disc) enseña cómo.

## 9. Graba las copias

¿Está todo como quieres? Haz clic en **Grabar**, luego en **Grabar una imagen ISO**, y elige otra vez la misma imagen. Pon en **Copias** el número de discos y haz clic en el botón azul **Grabar**.

![Cinco copias pedidas, en la ventana de grabación](wedding-copies)

Cuando termina cada disco, BDStyler lo comprueba, lo expulsa y pide el siguiente. Pon un disco virgen y cierra la bandeja: la grabación siguiente empieza sola.

> [!NOTE]
> Las series de copias solo se han probado en una grabadora simulada: quédate cerca durante los dos primeros discos. En macOS y Linux todavía no se ha probado ninguna grabación; en macOS, graba las copias de una en una.

Escribe en los discos con un rotulador especial para discos y no les pegues nunca una etiqueta de papel: puede desequilibrar el disco en el reproductor.

## ¿Y ahora qué?

- [Menús a tu gusto](tutorial:look): contornos, sombras, formas y música.
- [Compartir plantillas](tutorial:share-a-template), para usar el mismo menú en otra boda.
