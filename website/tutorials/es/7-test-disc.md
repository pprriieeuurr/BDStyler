+++
title = "Grabar sin tirar discos"
summary = "Primero un disco regrabable y luego el definitivo, que se vuelve a leer y se compara."
goal = "Un disco probado en tu propio reproductor antes de la grabación definitiva, y copias que puedes comprobar una por una."
minutes = 20
needs = [
    "Un proyecto listo, como el de [Tu primer disco](tutorial:first-disc)",
    "Una grabadora de Blu-ray",
    "Un BD-RE de 25 GB, que se puede borrar, y un BD-R para el disco definitivo",
    "Tu reproductor Blu-ray",
]
cover = "test-disc"
cover_alt = "El menú del disco de ejemplo: la vuelta a Islandia en cuatro vídeos"
+++

Un BD-R se graba una vez y para siempre. Un BD-RE se puede borrar y volver a grabar cientos de veces. Así que haz como los profesionales: prueba en un BD-RE y entrega en un BD-R. Este tutorial enseña también las comprobaciones que descubren un error antes de que te cueste un disco.

El disco de ejemplo es la vuelta a Islandia en cuatro vídeos cortos. Que sean cortos es buena idea: una prueba de cinco minutos es una prueba que se hace de verdad.

## 1. Lee las comprobaciones

Abre tu proyecto y haz clic en **Compilar**. En **Comprobaciones**, cada línea lleva un signo:

- Un círculo rojo con un signo de exclamación lo detiene todo: un vídeo que falta, un menú sin botones. La línea dice qué hacer.
- Un triángulo naranja es una advertencia: el disco se puede crear, pero algo no será como quizá esperas.
- Una marca verde es una buena noticia: todo cabe en el disco, por ejemplo.
- Una «i» gris es solo información, como la calidad de los vídeos.

![Cuatro advertencias sobre la velocidad de imagen, y el botón que las corrige todas](test-disc-checks)

Aquí, las cuatro advertencias dicen lo mismo: los vídeos van a 25 imágenes por segundo y el disco, a 23,976. La línea azul ofrece el remedio. Haz clic en **Usar 25 fps** y las cuatro desaparecen. En su lugar queda una sola: los discos a 25 imágenes por segundo solo se han probado en un reproductor. Es una buena razón para probar primero el tuyo en un BD-RE.

## 2. Crea el disco, con su imagen

1. Deja marcada la casilla de la imagen ISO. La imagen es un solo archivo que contiene todo el disco: es lo que vas a grabar, y con ella se compararán los discos.
2. Deja sin marcar **Modo borrador**. Es rápido, pero lo que sale solo sirve para echar un vistazo en el ordenador, nunca para un disco.
3. Haz clic en el botón azul **Compilar**.

## 3. Haz el diagnóstico

Espera a que la ventana diga **Terminado.** Después, haz clic en **Diagnosticar el disco**. El diagnóstico empieza solo.

![El diagnóstico: lo que contiene el disco y el resultado de todas las comprobaciones](test-disc-diagnosis)

BDStyler abre el disco como si no lo hubiera visto nunca: cuenta los vídeos, los menús y los idiomas, sigue los botones y lo compara todo con tu proyecto. Si tu ffmpeg incluye libbluray, la biblioteca que usa VLC, BDStyler le pide que abra el disco también.

Cierra esta ventana cuando hayas leído el resultado.

## 4. Míralo en el ordenador

VLC abre la carpeta del disco o la imagen ISO. Es una buena manera de comprobar los vídeos, el sonido y los subtítulos. No juzgues ahí los menús: VLC no muestra todos los tipos de menús de Blu-ray. Para eso está la simulación, con **F5**.

## 5. Graba el BD-RE

> [!NOTE]
> Hasta ahora, esto solo se ha hecho en Windows, con un único modelo de grabadora. En macOS y Linux todavía no se ha probado ninguna grabación: quizá prefieras **Herramienta del sistema**, en la ventana de grabación. Ese botón entrega la imagen al programa que usa tu sistema para grabar discos.

1. Pon el BD-RE en la grabadora. Haz clic en **Grabar**, arriba en la ventana, y luego en **Grabar una imagen ISO**.
2. Elige la imagen que acabas de crear. Está junto a tu proyecto y se llama `BDSTYLER.iso`.
3. Deja **Velocidad** en **Automática** y marcada la casilla **Comprobar el disco después de la grabación**.
4. Haz clic en el botón azul **Grabar**.

Un BD-RE nuevo se formatea primero, y eso es rápido. Después, la grabación tarda más o menos el doble que la de un BD-R. La comprobación que sigue vuelve a leer todo lo que se ha escrito.

## 6. Pruébalo en el reproductor

Esta es la única prueba que cuenta. Siéntate en el sofá, con el mando a distancia en la mano, y repasa esta lista:

1. El menú aparece solo, con el botón correcto resaltado.
2. Las flechas van adonde esperas, y se llega a todos los botones.
3. Cada botón hace lo que dice: el vídeo, el capítulo, el idioma.
4. Al final de cada vídeo, el disco va adonde tú quieres.
5. La tecla que vuelve a mostrar el menú funciona durante un vídeo.
6. Los textos se leen desde tu sitio, y nada se corta en los bordes.

Apunta lo que quieras cambiar.

¿Y si el reproductor ni siquiera lee el disco? Algunos reproductores no leen los BD-RE: prueba con un BD-R antes de buscar un error.

## 7. Corrige y vuelve a grabar

Cambia tu proyecto y crea el disco otra vez. BDStyler no escribe encima de la imagen anterior: la nueva se llama `BDSTYLER_2.iso`, y la siguiente, `BDSTYLER_3.iso`.

Pon otra vez el mismo BD-RE en la grabadora y graba la imagen nueva. BDStyler ve que el disco no está vacío y te pregunta antes de borrarlo. En macOS, en cambio, no puede ver lo que contiene un disco.

![Antes de borrar un disco, BDStyler dice lo que contiene y te pide que confirmes](test-disc-erase)

Todos los discos hechos en un ordenador se llaman «BDSTYLER»: asegúrate de que este es el de tu prueba anterior y responde **Sí**. Repítelo tantas veces como haga falta: este disco está hecho para eso.

## 8. Graba el disco definitivo

¿Está todo bien en el televisor? Pon un BD-R en la grabadora y graba la imagen de tu última prueba, la que lleva el número más alto. Al final, lo que importa es esta línea:

![El resultado de la comprobación: el disco es idéntico a la imagen](test-disc-verified)

**Disco grabado y comprobado: es idéntico a la imagen.** No cambia ni un solo byte. Si quieres varios discos, indícalo en **Copias**: cada uno se comprueba de la misma manera. Hasta ahora, esto solo se ha probado en una grabadora simulada.

> [!TIP]
> Conserva la imagen ISO. Dentro de un año, pon un disco en la grabadora, haz clic en **Grabar** y luego en **Grabar una imagen ISO**, elige la imagen y haz clic en **Comprobar un disco**: BDStyler vuelve a leer el disco y te dice si sigue en buen estado. También esto se ha probado solo en una grabadora simulada, y no funciona en macOS.

## 9. Háblanos de tu reproductor

Hasta ahora, solo dos reproductores han leído discos hechos con BDStyler, y casi todos eran discos de la versión 1. Bueno o malo, tu resultado vale mucho para la próxima persona que tenga el mismo reproductor. [Dinos](guide:11-troubleshooting#getting-help) su marca y su modelo, y qué ha funcionado.

## ¿Y ahora qué?

- [Grabar](guide:10-burning) en la guía del usuario: qué discos comprar, por qué 2× y todos los ajustes.
- [La grabación ha fallado](guide:11-troubleshooting#the-burn-failed): qué probar entonces.
- [Qué se ha probado, y en qué](advanced:10-compatibility-and-limits#what-was-tried-on-what): los reproductores, la grabadora, los sistemas (en inglés).
