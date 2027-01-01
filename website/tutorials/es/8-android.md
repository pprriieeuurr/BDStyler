+++
title = "Un disco desde el móvil"
summary = "Ocho vídeos, una plantilla y una imagen ISO, que luego graba un ordenador."
goal = "Los vídeos del año, fuera del móvil y en un disco con su menú. El teléfono crea el disco y un ordenador lo graba."
minutes = 20
needs = [
    "Un teléfono o una tableta con Android 8 o posterior",
    "Hasta ocho vídeos guardados en él",
    "Su cargador",
    "Solo para la grabación: un ordenador con [BDStyler](page:download), un disco virgen y una grabadora de Blu-ray",
]
cover = "android"
cover_alt = "El menú del disco de ejemplo: ocho vídeos de un año"
+++

Los mejores vídeos de la familia suelen quedarse en el móvil. La aplicación Android de BDStyler hace con ellos un Blu-ray de verdad, con menú y todo. El teléfono se encarga de todo menos de grabar: ningún teléfono tiene grabadora de Blu-ray.

> [!NOTE]
> Esto se ha hecho con un solo modelo de teléfono, un Galaxy S26 Ultra, y con una de las primeras versiones de la aplicación. Si el tuyo se comporta de otra manera, cuéntanoslo.

## 1. Instala BDStyler en el teléfono

1. En el teléfono, abre la [página de descargas](page:download) de este sitio y descarga el archivo para Android.
2. Abre el archivo. Android te pregunta, una sola vez, si tu navegador puede instalar aplicaciones: dale permiso y sigue con la instalación.

ffmpeg, que convierte los vídeos, ya viene dentro.

## 2. Elige tus vídeos

Abre BDStyler. En **Disco de vídeos**, toca **Elegir vídeos**, elige hasta ocho y confirma con **Aceptar**.

> [!NOTE]
> Muchos teléfonos recientes filman en HDR, que BDStyler no convierte: en el disco, los colores de esos vídeos se ven pálidos o apagados. Cuando filmes para un disco, desactiva el HDR.

## 3. Elige una plantilla

En **Plantilla**, toca la que quieras. **Recuerdos** está hecha para vídeos que no tienen nada que ver entre sí: un botón por vídeo, hasta ocho. Después, toca **Preparar el disco**.

El teléfono examina los vídeos y te dice cuánto ocupará el disco como máximo. El trabajo necesita el doble, para el disco y luego para su imagen. Si el teléfono no tiene tanto espacio, lo dice ahora, no al cabo de una hora.

## 4. Escribe los textos de los menús

1. Escribe el **Nombre del disco**: «Nuestro año», por ejemplo.
2. Mira la lista de los vídeos, justo encima. El teléfono los ha ordenado por el nombre de sus archivos, y muestra cuál es «Vídeo 1», «Vídeo 2»…
3. En **Textos de los menús**, escribe el título y luego el nombre de cada botón, en ese mismo orden: «La nieve», «El carnaval», «El jardín»…

## 5. Crea el disco

1. Enchufa el teléfono: este trabajo gasta mucha batería.
2. Deja desactivado **Modo borrador**. Es rápido, pero sus discos son solo para probar, nunca para grabar.
3. Toca **Compilar el disco**.

El teléfono tarda más o menos lo que duran los vídeos, a menudo más. Puedes apagar la pantalla o usar otras aplicaciones: una notificación muestra el avance. Al final, el teléfono comprueba el disco por sí solo.

## 6. Copia la imagen a un ordenador

El resultado es un solo archivo, una imagen ISO, en la carpeta `Download/BDStyler` del teléfono. Cópialo a un ordenador con un cable USB, una tarjeta de memoria o tu espacio en la nube. Un disco lleno es un archivo de hasta 25 GB: lo más rápido es el cable.

## 7. Grábala

> [!NOTE]
> Hasta ahora, BDStyler solo ha grabado discos en Windows. En macOS y Linux, quizá prefieras **Herramienta del sistema**, en la ventana de grabación: entrega la imagen al programa que usa tu sistema para grabar discos.

1. En el ordenador, abre BDStyler y haz clic en **Grabar una imagen ISO**, en la lista de la izquierda. Si hay un proyecto abierto, haz clic antes en **Archivo**.
2. Elige la imagen que viene del teléfono.
3. Pon un disco virgen en la grabadora y haz clic en el botón azul **Grabar**.

![La imagen del teléfono, lista para grabarse en el ordenador](android-burn)

Al final, BDStyler vuelve a leer el disco y lo compara con la imagen.

## Para ir más allá en el teléfono

La parte **Proyectos** de la aplicación abre proyectos enteros, con sus menús, sus títulos y los ajustes del disco. En una tableta grande, puesta en horizontal, incluso tienes una ventana como la del ordenador.

A partir de BDStyler 2.11.0, también puedes seleccionar varios elementos a la vez, copiarlos y pegarlos, probar los menús con un mando a distancia en la pantalla y crear tus propias plantillas.

> [!WARNING]
> Este editor todavía no se ha usado en un teléfono de verdad, y en una tableta solo se ha visto en marcha. Nada de lo que añade la versión 2.11.0 se ha probado todavía en un teléfono ni en una tableta. Guarda una copia de un proyecto antes de cambiarlo ahí.

## ¿Y ahora qué?

- [BDStyler en Android](guide:12-android) en la guía del usuario.
- [Grabar sin tirar discos](tutorial:test-disc), para probar el disco antes de la grabación definitiva.
