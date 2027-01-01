+++
title = "Varios idiomas"
summary = "Dos pistas de audio, subtítulos en dos idiomas y un menú para elegir."
goal = "Una película en español y en inglés, con subtítulos o sin ellos, y un menú donde el espectador elige una sola vez para todo el disco."
minutes = 20
needs = [
    "BDStyler, [instalado](page:download) con ffmpeg",
    "Un archivo de vídeo que contenga dos pistas de audio",
    "Dos archivos de subtítulos, `.srt` por ejemplo",
    "Saber añadir un vídeo: lo explica [Tu primer disco](tutorial:first-disc)",
]
cover = "languages"
+++

En un Blu-ray, el espectador puede cambiar el sonido y los subtítulos con el mando a distancia, pero solo a tientas. Un menú con «Español», «Inglés» e «Inglés con subtítulos» es mucho más cómodo. Así se hace uno.

> [!NOTE]
> BDStyler usa las pistas de audio que hay dentro del archivo de vídeo. Si tu segundo idioma está en un archivo aparte, reúne primero los dos en un solo archivo de vídeo, con un programa como MKVToolNix.

## 1. Crea el proyecto

1. Haz clic en **Todas las plantillas** (si hay un proyecto abierto, haz clic antes en **Archivo**), elige **Película** y sus colores **Azul noche**, y haz clic en **Crear el proyecto**.
2. Haz doble clic en **Película**, en la lista de la izquierda, y elige tu película.
3. Guarda el proyecto junto a la película con **Ctrl+S**.

En las imágenes de este tutorial, el menú ya tiene sus textos y una foto: [Tu primer disco](tutorial:first-disc#5-write-your-texts) enseña a ponerlos.

## 2. Comprueba las pistas de audio

Haz clic en **Película**, en la lista de la izquierda, y baja por la pestaña **Título** hasta **Pistas de audio**: cada línea es una pista del archivo. Fíjate en dos columnas:

- **Idioma** es un código de tres letras: `spa` para el español, `eng` para el inglés. Si una línea pone `und`, haz doble clic en ella y corrígela: los reproductores muestran ese idioma.
- **Disco** es el número que tiene la pista en el disco. Apunta esos números: los botones los van a necesitar, salvo si eligen por idioma (paso 8).

La primera pista es la que suena cuando no se elige nada. Las flechas que hay debajo de la tabla cambian el orden.

## 3. Añade los subtítulos

Justo debajo, en **Subtítulos**, haz clic en **Añadir** y elige tus dos archivos. BDStyler lee el idioma en sus nombres: `La travesía.es.srt` está en español, y `La travesía.en.srt`, en inglés.

![Dos pistas de audio y dos de subtítulos, cada una con su idioma y su número en el disco](languages-tracks)

Deja **Al inicio** como está: la película empieza sin subtítulos, salvo que un botón los pida.

## 4. Haz un menú a partir de otro

El menú de capítulos ya tiene el aspecto que buscas. Cópialo.

1. Haz clic en el menú **Capítulos**, a la izquierda, y luego en una parte vacía del propio menú: las teclas para copiar solo funcionan ahí. Pulsa **Ctrl+A** para seleccionarlo todo y después **Ctrl+C**.
2. Haz clic en **Nuevo menú**, en la barra de herramientas, y pulsa **Ctrl+V**. Ahí está todo, en el mismo sitio.
3. Solo falta el fondo. Haz clic en **Fondo**, la última fila de las capas, y ponle la imagen de los otros menús. Si solo tienen un color, escribe su código: aquí, `#08101F`.
4. Haz doble clic en el título del menú. A la derecha, cambia el texto de **Contenido** por «IDIOMAS».
5. Haz clic en un botón de la segunda fila, mantén pulsada **Ctrl** y haz clic en los otros dos. Después, pulsa **Supr**.
6. Escribe una **Etiqueta** nueva para los tres que quedan: «Español», «Inglés», «Inglés con subtítulos».

A la izquierda, haz clic derecho en el menú nuevo, elige **Renombrar** y llámalo «Idiomas». Ese nombre es solo para ti.

## 5. Decide qué hace cada botón

Estos botones todavía llevan a un capítulo. Haz clic en el primero. En la pestaña **Propiedades**, en **Acciones al validar**, cambia su acción y añade dos más con el botón **+**:

1. **Elegir la pista de audio**, con el número 1.
2. **Elegir los subtítulos**, en **Desactivados**.
3. **Ir a un menú**, en **(menú principal)**.

Los otros dos botones llevan las mismas tres acciones, con otros números:

| Botón | Pista de audio | Subtítulos |
|---|---|---|
| Español | 1 | Desactivados |
| Inglés | 2 | Desactivados |
| Inglés con subtítulos | 2 | 1 |

![El tercer botón elige la segunda pista de audio y los primeros subtítulos, y después vuelve al menú principal](languages-button)

> [!TIP]
> Un botón solo da un salto, y el salto va al final: primero lo que se elige y después el menú o la película.

> [!NOTE]
> A partir de BDStyler 2.11.0, también puedes elegir una pista por su idioma: pon **Elegir por** en **Idioma** y elige el **Idioma**. El paso 8 explica cuándo ayuda.

## 6. Pon un botón que lleve a este menú

1. Vuelve al menú principal. Haz clic en el botón **Capítulos** y pulsa **Ctrl+D** para copiarlo.
2. Arrastra la copia debajo de los otros dos y escribe «Idiomas» en **Etiqueta**.
3. Su acción ya es **Ir a un menú**: elige «Idiomas» en la lista.
4. En la pestaña **Navegación**, haz clic en **Calcular la navegación del menú**. Hazlo también en el menú nuevo.

![El tercer botón del menú principal lleva a los idiomas](languages-main)

## 7. Prueba los tres botones

Abre el menú «Idiomas» y pulsa **F5**. Elige «Inglés con subtítulos» con las flechas y pulsa **Intro**: estás de vuelta en el menú principal. Pulsa **Intro** en **Reproducir**.

![La simulación dice con qué pista de audio y con qué subtítulos se reproduce la película](languages-simulation)

La simulación muestra las pistas con las que se reproduciría la película: la segunda pista de audio y los primeros subtítulos. Prueba los otros dos botones de la misma manera.

## 8. Cuidado con el orden de las pistas

El disco recuerda la elección para todos los vídeos que vienen después. Con un número de pista, recuerda un *número*, no un idioma. Si el inglés es la segunda pista de la película y la primera de un extra, el extra se oirá en español.

Por eso, pon las pistas en el mismo orden en todos los vídeos del disco, con las flechas que hay debajo de las tablas. O elige por idioma: en **Elegir la pista de audio** y **Elegir los subtítulos**, pon **Elegir por** en **Idioma**. Cada vídeo toma entonces su primera pista en ese idioma, esté en el orden que esté. Un vídeo sin ese idioma reproduce su primera pista de audio y conserva sus propios subtítulos, y las **Comprobaciones** te avisan. Para desactivar los subtítulos, deja **Número de pista** con **Desactivados**. Elegir por idioma es nuevo en BDStyler 2.11.0 y todavía no se ha probado en ningún reproductor de salón.

## ¿Y ahora qué?

- [Menús a tu gusto](tutorial:look), para darle más gracia a este menú.
- [Las pistas de audio](guide:05-videos-and-titles#audio-tracks) y [los subtítulos](guide:05-videos-and-titles#subtitles) en la guía del usuario: el tamaño y el color de los subtítulos, su desfase, el sonido conservado tal cual.
