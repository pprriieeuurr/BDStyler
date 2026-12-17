# 8. Probar el disco en la pantalla

Antes de pasar una hora convirtiendo vídeos y de gastar un disco virgen, prueba el disco en BDStyler. La
**simulación** hace funcionar los menús como lo hará un reproductor: el botón que resalta primero, adónde
lleva cada flecha, qué hace cada botón, qué viene después del final de cada título y qué hace la tecla
**Top Menu**.

## Iniciar y detener

Pulsa **F5**, o haz clic en **Simulación** en la pestaña **Vista** o en la barra de estado. El editor deja
de editar: el menú mostrado se convierte en una pantalla de televisor, con su botón predeterminado
resaltado. Pulsa **Inicio** para empezar por el menú principal, como hace la tecla **Top Menu**. Pulsa **F5** otra vez,
o haz clic en **Edición**, para volver a la edición.

## Las teclas

| Tecla | Tecla del mando | Hace |
|---|---|---|
| ↑ ↓ ← → | flechas | mueven el resaltado entre los botones, como indica la navegación |
| **Intro**, **Espacio** | OK | valida el botón resaltado: su aspecto **Activado** parpadea y luego ocurren sus acciones |
| **Inicio** | Top Menu | vuelve al menú principal, desde cualquier sitio |
| **Av Pág** | Siguiente | capítulo siguiente del título en reproducción |
| **Re Pág** | Anterior | capítulo anterior del título en reproducción |
| **Fin** | | salta al final del título en reproducción, para ver qué viene después |

![La simulación: el primer título, iniciado desde el menú y detenido en su segundo capítulo, con sus capítulos, las pistas elegidas y las teclas del mando a distancia](../../images/simulation.png)

## Lo que ves

* **En un menú**: el menú tal como se grabará, con el botón resaltado en su aspecto **Seleccionado**.
* **Cuando se reproduce un título**: su nombre, el capítulo en curso y las pistas de audio y de subtítulos
  que usaría el reproductor, sobre una barra de sus capítulos. El vídeo en sí no se muestra, y el tiempo
  no pasa: usa **Av Pág**, **Re Pág** y **Fin** para moverte por el título.
* **La barra de estado** dice lo que ha hecho cada tecla, por ejemplo adónde lleva el final de un título.

La simulación sigue el disco tal como BDStyler lo escribirá: el idioma elegido con un botón se mantiene
en los títulos siguientes, el final de un título lleva adonde dice su ajuste **Al final**, y la tecla
**Top Menu** funciona en todas partes.

Si el proyecto todavía no puede convertirse en un disco (un hueco sin vídeo, por ejemplo), la simulación
hace funcionar igualmente los menús, y la barra de estado dice qué bloquea el resto.

## Lo que hay que comprobar

Una buena prueba, antes de cada disco:

1. Cada botón de cada menú se alcanza con las flechas, en un orden que resulta natural.
2. El botón resaltado al abrirse cada menú es el que esperas.
3. Cada botón hace lo que dice su etiqueta: el título correcto, el capítulo correcto, el idioma correcto.
4. El final de cada título lleva a algún sitio con sentido (normalmente, de vuelta a un menú).
5. **Inicio** (Top Menu) vuelve al menú principal desde un título y desde cada menú.
6. Los textos se leen bien y se quedan dentro de las zonas seguras (**Ver › Zonas seguras** en la
   interfaz clásica, **Vista › Mostrar › Zonas seguras** en la moderna).

La simulación no reproduce los vídeos, ni la música de los menús, ni los subtítulos, y no puede saber cómo
se comportará un reproductor concreto. Parte del menú abierto, así que tampoco reproduce el título que
inicia el disco ([Vídeos y títulos](05-videos-and-titles.md#reproducir)). Ver el disco grabado en tu
reproductor sigue siendo la prueba final.

Siguiente: [Crear el disco](09-making-the-disc.md).
