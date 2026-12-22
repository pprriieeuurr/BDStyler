# 7. Los botones

Un botón es lo que hace interactivo un menú: el espectador lo resalta con las flechas del mando a
distancia y lo valida con **OK**. Cada botón tiene un **aspecto** (en tres estados), una o varias
**acciones** y unos **vecinos** (el botón al que lleva cada flecha).

Añade uno con **Botón**, en la barra de herramientas (o **B**). Sus propiedades llenan el panel derecho: su
etiqueta y sus acciones en la pestaña **Propiedades**, su aspecto en la pestaña **Estilo** y las flechas en
la pestaña **Navegación**.

## La etiqueta y la fuente

* **Etiqueta** (pestaña **Propiedades**): el texto escrito en el botón, como «Reproducir» o «Capítulo 3».
* **Fuente**, **Tamaño**, **Negrita**, **Cursiva** (pestaña **Estilo**): como en un texto.

## El aspecto, en tres estados

Un botón se dibuja tres veces, porque el espectador debe ver dónde está el resaltado:

* **Normal**: el botón cuando no está resaltado;
* **Seleccionado**: el botón resaltado por las flechas;
* **Activado**: el botón en el momento en que se pulsa **OK**, antes de que ocurra su acción.

La sección **Apariencia (3 estados)** de la pestaña **Estilo** tiene una pestaña por estado, con:

* **Fondo**: el color del interior del botón (totalmente transparente para un botón hecho solo de texto);
* **Borde** y **Grosor**: el marco que lo rodea;
* **Texto**: el color de la etiqueta.

**Radio de las esquinas** redondea las esquinas, para los tres estados. Para ver todos los botones del
menú en un estado, usa **Ver**, abajo en la ventana: **Estado normal**, **Estado seleccionado** o **Estado
activado**.

> [!TIP]
> Haz que el estado **Seleccionado** destaque claramente: otro color de fondo, o un borde grueso. En un
> televisor visto desde el sofá, un cambio sutil pasa desapercibido.

## Lo que hace un botón: sus acciones

La sección **Acciones al validar** de la pestaña **Propiedades** enumera lo que ocurre cuando el espectador
pulsa **OK**. El botón **+** (**Añadir una acción**) añade una; para cada acción, elige su tipo:

| Acción | Hace | Ajustes |
|---|---|---|
| **Ninguna acción** | nada | |
| **Reproducir un título** | reproduce un título desde el principio | **Título** |
| **Ir a un menú** | muestra un menú | **Menú**; **(menú principal)** sigue al menú principal aunque lo cambies más tarde |
| **Reproducir desde un capítulo** | reproduce un título desde uno de sus capítulos | **Título**, **Capítulo** |
| **Elegir la pista de audio** | cambia la pista de sonido | **Pista de audio**: su número en el disco |
| **Elegir los subtítulos** | muestra una pista de subtítulos, o ninguna | **Subtítulos**: su número, o **Desactivados** |

Un botón puede combinar acciones: **Elegir la pista de audio** 2, luego **Elegir los subtítulos** 1, luego
**Reproducir un título**: el espectador obtiene la película en el segundo idioma con los primeros
subtítulos. El orden de la lista no importa para los ajustes, pero:

* un botón hace **un solo salto**: solo se conserva el primer **Reproducir** o **Ir a**, y las
  comprobaciones lo dicen si hay más;
* los números de las pistas son los de la columna **En el disco** de la [pestaña
  Título](05-videos-and-titles.md#pistas-de-audio).

**Subir**, **Bajar** y **Eliminar la acción** reordenan y quitan acciones. BDStyler resume las acciones de
un botón en una frase, como «Elegir la pista de audio 2 y luego Reproducir el título «Película»».

### El idioma elegido se recuerda

Cuando un botón elige una pista de audio o unos subtítulos, el disco lo recuerda: **cada título que se
inicie después** reproduce esa pista, si tiene una pista con ese número. Un título que no la tiene
reproduce su primera pista de audio, y sus propios subtítulos **Al inicio**. Así funciona un menú
«Idiomas»: el espectador elige una vez, y todo el disco lo sigue.

> [!NOTE]
> El disco recuerda un **número**, no un idioma. Si la «pista 2» es el inglés en un título y un
> comentario en otro, el espectador obtendrá el comentario en ese. Da el mismo orden a las pistas de todos
> los títulos.

### En el menú emergente de un título

Los botones de un [menú emergente](05-videos-and-titles.md#menú-emergente) tienen las mismas acciones, con
algunas diferencias:

* **Cada botón cierra el menú.** Un botón sin acción solo hace eso: donde los demás menús dicen **Ninguna
  acción**, aquí pone **Cerrar el menú**.
* **Elegir la pista de audio** y **Elegir los subtítulos** actúan enseguida sobre la película, que sigue. Las
  pistas son las del título, en una lista que da sus números y sus idiomas. La elección se recuerda para los
  títulos que se inicien después, como más arriba. Si el título ya no tiene esa pista, el botón deja el
  sonido o los subtítulos como están, y las comprobaciones lo dicen.
* **Reproducir desde un capítulo** del mismo título va a él sin volver a iniciar la película. Los capítulos
  también están en una lista, con sus nombres y sus instantes.
* **Ir a un menú**, y **Reproducir un título** o **Reproducir desde un capítulo** cuando se trata de otro
  título, salen de la película, como hacen los botones de cualquier menú.

## Pasar de un botón a otro: la navegación

En un reproductor, las flechas del mando van de un botón al siguiente. Para cada botón y cada flecha,
BDStyler guarda el botón al que lleva.

* **Calcular la navegación del menú**, en la pestaña **Navegación** de un botón (o del menú, sin nada
  seleccionado), las calcula todas a partir de la posición de los botones: ↓ va al botón más cercano por
  debajo, y así sucesivamente. Vuelve a ejecutarlo después de mover botones.
* Para cambiar una a mano, la pestaña **Navegación** de un botón tiene una lista por dirección (**Arriba**,
  **Abajo**, **Izquierda**, **Derecha**); **(ninguno)** significa que esa flecha no hace nada.
* **Seleccionado al abrir el menú** convierte este botón en el que está resaltado cuando aparece el menú
  (el **Botón predeterminado** del menú).

**Ver › Enlaces de navegación** dibuja flechas entre los botones, y **Ver › Números de los botones** los
numera, para comprobar los caminos de un vistazo. La mejor comprobación es la
[simulación](08-trying-the-disc.md): ve a todas partes con las flechas.

Las comprobaciones de la ventana **Compilar el disco** te avisan de un botón al que no llega ninguna
flecha.

## Las miniaturas de vídeo

La sección **Miniatura de vídeo** de la pestaña **Propiedades** puede reservar la parte superior de un
botón para una imagen de un título (**Título de origen**, **Momento**). Hoy esa zona muestra un símbolo de
reproducción, en el editor y en el disco: tomar la imagen del vídeo está previsto para una versión
posterior. Para tener una imagen real ahora, captura un fotograma de tu vídeo con un reproductor de vídeo,
guárdalo como archivo PNG o JPEG y añádelo como **Imagen** bajo el botón.

Ya puedes elegir el **momento** sobre la imagen en lugar de escribirlo: **Elegir en la imagen…**, bajo el
momento, abre la imagen del título de origen. Muévete por ella como en los
[capítulos](05-videos-and-titles.md#colocar-los-capítulos-en-la-imagen) (control deslizante, teclas, **‹**
y **›**), o escribe un instante, y luego haz clic en **Elegir esta imagen**. La elección es un paso de
**Ctrl+Z**, y el momento es el de una imagen del vídeo. El botón está atenuado, con el motivo en su
información emergente, hasta que el botón tiene un título de origen cuyo vídeo se ha analizado.

## Los botones ocultos

Un botón cuya casilla **Visible** está desmarcada no se muestra ni se graba. Las flechas de los demás
botones que llevaban a él dejan entonces de hacer nada: vuelve a hacer clic en **Calcular la navegación del
menú**. Las comprobaciones enumeran cada botón oculto, por si alguno se ocultó por error.

Siguiente: [Probar el disco en la pantalla](08-trying-the-disc.md).
