# Guía del usuario de BDStyler

Esta guía es para todo el mundo y no da nada por sabido: tienes vídeos (una película, una boda, unas
vacaciones, un concierto…) y te gustaría un **disco Blu-ray** que lea un reproductor de salón, con un menú
diseñado por ti (desde la 2.6.0, un disco así también se puede crear en un DVD, como experimento:
[Discos AVCHD en DVD](09-making-the-disc.md#discos-avchd-en-dvd-experimental)). No hace falta saber cómo
funciona un Blu-ray por dentro: la guía explica cada palabra la primera vez que aparece, y el
[glosario](13-glossary-and-faq.md#glosario) las reúne todas.

La guía sigue **BDStyler 2.14**, cuya ventana, nueva en la 2.0, es igual en Windows, Linux y macOS
([la ventana](04-the-window.md) muestra sus partes). La versión 2.1 crea los mismos discos que la
versión 1.6, salvo por los efectos de los menús (contornos, sombras, degradados, formas giradas, imágenes
translúcidas) ([cómo conseguirla](02-installing.md#descargar-bdstyler)). El
[menú emergente de un título](05-videos-and-titles.md#menú-emergente) es nuevo en la 2.4.0 (experimental).

Novedades de la 2.14.0: con **Sonido original**, una
[pista TrueHD se copia](05-videos-and-titles.md#el-sonido-de-una-pista-convertido-o-el-original) tal cual,
Dolby Atmos incluido, con un núcleo AC-3 que BDStyler le añade (experimental, sin probar en ningún reproductor).

Novedades de la 2.13.0: la etiqueta de un botón puede tener [contorno y sombra](07-buttons.md#el-contorno-y-la-sombra-de-la-etiqueta),
una plantilla se puede [aplicar al proyecto abierto](06-menus.md#dar-a-tu-proyecto-los-menús-de-una-plantilla),
los capítulos se pueden [leer de un archivo](05-videos-and-titles.md#archivos-de-capítulos) y un menú puede
[hacer algo pasado un tiempo](06-menus.md#lo-que-sigue-a-un-menú) (experimental); **Izquierda** y **Derecha**
pasan además de una fila de una cuadrícula de botones a la siguiente. Nada de lo nuevo en la 2.13.0 se ha
probado en un reproductor de salón.

Novedades de la 2.12.0: [**Añadir un hueco vacío**](05-videos-and-titles.md#añadir-un-hueco-vacío) da a un
proyecto más huecos de vídeo que vídeos tiene, para una plantilla propia (probado solo con pruebas
automáticas).

Novedades de la 2.11.0: un botón puede [reproducir títulos seguidos](07-buttons.md#reproducir-títulos-seguidos)
y [elegir el sonido y los subtítulos por su idioma](07-buttons.md#elegir-por-el-idioma). El
[botón de reanudar](07-buttons.md#el-botón-de-reanudar-experimental), los
[pases de fotos](05-videos-and-titles.md#pases-de-fotos-experimental) y la
[importación de un proyecto de DVDStyler](04-the-window.md#importar-un-proyecto-de-dvdstyler-experimental) son
nuevos y experimentales. Nada de lo nuevo de la 2.11.0 se ha probado en un reproductor de salón. El [editor de
Android](12-android.md) gana la selección de varios elementos, copiar y pegar, la simulación y tus propias
plantillas; nada de ello se ha probado todavía en un teléfono ni en una tableta.

Esta traducción sigue la [versión inglesa](../en/README.md), que es la de referencia. Las capturas de
pantalla muestran la interfaz en inglés; los nombres de los botones y menús se dan aquí tal como BDStyler
los muestra en español.

> [!IMPORTANT]
> BDStyler es joven. Sus discos los comprueban programas independientes, pero **hasta ahora solo dos
> reproductores de salón los han leído** (un LG BD350 y un Panasonic DP-UB150). Antes de grabar un disco importante, lee
> [lo que se ha probado](../../advanced-guide/10-compatibility-and-limits.md) (en inglés) y, si puedes,
> prueba primero con un [disco regrabable](10-burning.md#qué-disco-comprar).

## Contenido

1. [Qué hace BDStyler](01-what-bdstyler-does.md): un disco con menús, lo que necesitas, las palabras que
   conviene conocer.
2. [Instalar BDStyler](02-installing.md): Windows, macOS, Linux y ffmpeg, que BDStyler necesita.
3. [Tu primer disco, paso a paso](03-first-disc.md): de tus vídeos a un disco grabado, de una sola vez.
4. [La ventana](04-the-window.md): la barra de herramientas, los paneles, la vista Archivo, cada botón y la
   importación de un proyecto de DVDStyler.
5. [Vídeos y títulos](05-videos-and-titles.md): añadir vídeos, el menú emergente de un título, capítulos,
   pistas de audio, subtítulos, pases de fotos.
6. [Los menús](06-menus.md): fondos, textos, imágenes, formas, música, colores, composición.
7. [Los botones](07-buttons.md): lo que hace un botón, su aspecto y cómo pasa el mando a distancia de uno
   a otro.
8. [Probar el disco en la pantalla](08-trying-the-disc.md): la simulación del mando a distancia.
9. [Crear el disco](09-making-the-disc.md): compilar y comprobar lo que se ha creado.
10. [Grabar](10-burning.md): qué discos comprar, la grabadora, cómo grabar sin riesgos, varias copias y
    cómo comprobar un disco después.
11. [Cuando algo va mal](11-troubleshooting.md): los problemas habituales y sus soluciones.
12. [BDStyler en Android](12-android.md): un disco con los vídeos del teléfono y el editor de proyectos.
13. [Glosario y preguntas](13-glossary-and-faq.md).

## Otros documentos

* La [guía avanzada](../../advanced-guide/README.md) (en inglés) es para quien quiera saber exactamente
  qué va en el disco, manejar BDStyler desde la línea de comandos o ajustar lo que la interfaz no muestra.
* La [referencia](../../reference/README.md) (en inglés) enumera cada comando, atajo de teclado y mensaje
  de las comprobaciones.
* La [portada de la documentación](../../README.md) enumera todo lo demás, incluidos los documentos para
  desarrolladores.

## Convenciones

* Las palabras en **negrita** son lo que ves en la pantalla: un botón, una pestaña, un menú, un campo.
* **Archivo › Preferencias** quiere decir: haz clic en **Archivo**, arriba en la ventana, y luego en
  **Preferencias**, en la lista de la izquierda de la [vista Archivo](04-the-window.md#la-vista-archivo).
  **Ver › Cuadrícula** quiere decir: haz clic en **Ver**, abajo en la ventana, y luego en **Cuadrícula**.
* Los atajos de teclado se escriben para Windows y Linux (**Ctrl+S**). En un Mac, usa **Cmd** (⌘) donde
  pone **Ctrl**.
