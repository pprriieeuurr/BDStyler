+++
title = "Una temporada entera"
summary = "Seis episodios y un botón que los reproduce todos."
goal = "Un menú con seis episodios, «Reproducir todo» y un botón más para «Tras las cámaras»: más de dos horas y media en un solo disco."
minutes = 20
needs = [
    "BDStyler, [instalado](page:download) con ffmpeg",
    "Tus episodios y un vídeo más",
    "Haber seguido [Tu primer disco](tutorial:first-disc), o saber moverte ya por la ventana",
]
cover = "series"
+++

Una serie, un curso, los partidos de una temporada: cuando varios vídeos del mismo tipo van uno tras otro, la plantilla **Serie** ya ha hecho casi todo el trabajo. Este tutorial añade lo que le falta: un botón para un séptimo vídeo.

## 1. Ponles nombre a los episodios

`Episodio 1`, `Episodio 2`, y así sucesivamente. No hace falta poner un cero delante: BDStyler sabe que `Episodio 2` va antes que `Episodio 10`. El vídeo extra se llama `Tras las cámaras`, para que quede el último.

## 2. Crea el proyecto y añádelo todo

1. Haz clic en **Todas las plantillas** (si hay un proyecto abierto, haz clic antes en **Archivo**), elige **Serie** y sus colores **Violeta**, y haz clic en **Crear el proyecto**.
2. Haz clic en **Añadir vídeos**, selecciona los siete archivos y ábrelos.
3. Guarda con **Ctrl+S**.

![Los seis episodios en sus huecos, y «Tras las cámaras» añadido al final](series-titles)

Los seis primeros vídeos han llenado los seis huecos. El séptimo se ha convertido en un *título* nuevo, al final de la lista: así llama BDStyler a cada vídeo del disco. Todavía no hay ningún botón que lleve a él.

## 3. Escribe los textos

Haz doble clic en el título de la serie y, a la derecha, escribe el tuyo en **Contenido**. Después, haz doble clic en el botón de cada episodio y escribe su nombre en **Etiqueta**: «1. La carta», «2. La llave»…

## 4. Ponle un botón al séptimo vídeo

Lo más rápido es copiar un botón que ya tenga el aspecto que buscas.

1. Haz clic en **Reproducir todo** y pulsa **Ctrl+D**: aparece una copia, un poco desplazada.
2. En la pestaña **Propiedades**, escribe su posición: **X** 640 y la misma **Y** que el primero, 290. Los dos botones quedan alineados.
3. En **Etiqueta**, escribe «Tras las cámaras».
4. En **Acciones al validar**, la copia todavía reproduce los episodios seguidos, como «Reproducir todo». Justo debajo, pon **Acción** en **Reproducir un título** y después, en **Título**, elige «Tras las cámaras».

![El botón nuevo, con su posición, su etiqueta y el título que reproduce](series-button)

## 5. Diles a las flechas adónde ir

En un mando a distancia, cada flecha tiene que llevar de un botón a otro. El botón nuevo todavía no entra en ese recorrido.

1. Abre la pestaña **Navegación** y haz clic en **Calcular la navegación del menú**. BDStyler deduce cada flecha de la posición de los botones.
2. Para ver el resultado, haz clic en **Ver**, abajo en la ventana, y luego en **Enlaces de navegación**.

![Las flechas del mando a distancia, dibujadas entre los botones](series-arrows)

Los números de los botones, igual que estas flechas, solo están ahí para ayudarte: nunca van al disco.

## 6. Vigila el tamaño

Seis episodios de 25 minutos y «Tras las cámaras» suman 2 horas y 45 minutos de vídeo. El medidor que hay arriba en la ventana está en rojo: en el peor de los casos, no cabrían.

![El medidor está en rojo, y su lista ofrece otro disco u otra calidad](series-size)

Haz clic en el medidor y elige **Ajustado al disco**: BDStyler calculará la calidad que llena el disco, ni más ni menos. Si tienes discos de 50 GB, elige además **BD-50 (50 GB, dos capas)**: los vídeos tendrán el doble de espacio.

> [!NOTE]
> En un disco de 25 GB, el medidor pasa entonces a ámbar: el disco quedará casi lleno. Con BDStyler todavía no se ha grabado ningún disco tan lleno, ni ninguno de 50 GB.

## 7. Prueba la temporada

Pulsa **F5**, ve hasta **Reproducir todo** y pulsa **Intro**. Empieza el primer episodio. Pulsa **Fin** para saltar a su final: le sigue el segundo, luego el tercero, y así hasta el sexto, que vuelve al menú.

Prueba después con un episodio de en medio. Empieza enseguida y, cuando termina, vuelve el menú: solo «Reproducir todo» reproduce los episodios seguidos. Haz clic en **Reproducir todo** para ver cuáles, en **Títulos que se reproducen seguidos**: marca ahí «Tras las cámaras» si quieres que siga al sexto episodio. Todavía no se ha probado esta acción en ningún reproductor de salón: compruébala en el tuyo cuando grabes el disco.

Por último, llega con las flechas hasta el botón «Tras las cámaras» y pulsa **Intro**.

## 8. Crea el disco

Haz clic en **Compilar**, lee las **Comprobaciones** y sigue como en [tu primer disco](tutorial:first-disc#9-make-the-disc).

## ¿Y ahora qué?

- [Varios idiomas](tutorial:languages), si tus episodios tienen dos pistas de audio.
- [Grabar sin tirar discos](tutorial:test-disc), antes de grabar el disco definitivo.
