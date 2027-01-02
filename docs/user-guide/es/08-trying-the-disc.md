# 8. Probar el disco en la pantalla

Antes de pasar una hora convirtiendo vídeos y de gastar un disco virgen, prueba el disco en BDStyler. La
**simulación** hace funcionar los menús como lo hará un reproductor: el botón que resalta primero, adónde
lleva cada flecha, qué hace cada botón, qué viene después del final de cada título y qué hace la tecla
**Top Menu**.

## Iniciar y detener

Pulsa **F5**, o haz clic en **Simulación** arriba en la ventana. El editor deja de
editar: el menú mostrado se convierte en una pantalla de televisor, con su botón predeterminado resaltado.
Pulsa **Inicio** para empezar por el menú principal, como hace la tecla **Top Menu**. Si el editor muestra el
[menú emergente de un título](06-menus.md#el-menú-emergente-de-un-título), ese título se reproduce desde el
principio, con su menú abierto. Pulsa **F5** otra vez, o haz clic en **Edición**, para volver a la edición.

## Las teclas

| Tecla | Tecla del mando | Hace |
|---|---|---|
| ↑ ↓ ← → | flechas | mueven el resaltado entre los botones, como indica la navegación |
| **Intro**, **Espacio** | OK | valida el botón resaltado: su aspecto **Activado** parpadea y luego ocurren sus acciones |
| **Inicio** | Top Menu | vuelve al menú principal, desde cualquier sitio |
| **AvPág** | Siguiente | capítulo siguiente del título en reproducción |
| **RePág** | Anterior | capítulo anterior del título en reproducción |
| **Fin** | | en un menú con [algo que hacer al final](06-menus.md#lo-que-sigue-a-un-menú), lo hace; durante un título, salta a su final, para ver qué viene después (en una [serie de títulos seguidos](07-buttons.md#reproducir-títulos-seguidos), el siguiente) |
| **P** | Pop-up | abre el menú emergente del título en reproducción, sobre él, o lo cierra |

![La simulación: el primer título, iniciado desde el menú y detenido en su segundo capítulo, con sus capítulos, las pistas elegidas y las teclas del mando a distancia](../../images/es/simulation.webp)

## Lo que ves

* **En un menú**: el menú tal como se grabará, con el botón resaltado en su aspecto **Seleccionado**.
* **Cuando se reproduce un título**: su nombre, el capítulo en curso y las pistas de audio y de subtítulos
  que usaría el reproductor, sobre una barra de sus capítulos. En una serie de títulos seguidos, la línea del
  capítulo dice además cuál se está reproduciendo («seguidos: título 2 de 6»). El vídeo en sí no se muestra (ni
  las fotos de un pase), y el tiempo no pasa: usa **AvPág**, **RePág** y **Fin** para moverte por el título.
* **Cuando su menú emergente está abierto**: el menú, sobre esa misma pantalla. Las flechas, **Intro** y el
  ratón actúan sobre sus botones, y cada uno de ellos lo cierra. Durante un título que no tiene menú
  emergente, **P** no hace nada, y la barra de estado lo dice.
* **La barra de estado** dice lo que ha hecho cada tecla, por ejemplo adónde lleva el final de un título.

La simulación sigue el disco tal como BDStyler lo escribirá: el idioma elegido con un botón se mantiene
en los títulos siguientes, una serie de títulos seguidos pasa de uno a otro, **Reanudar la reproducción**
retoma el vídeo que se dejó, el final de un título lleva adonde dice su ajuste **Al final**, y la tecla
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
6. Los textos se leen bien y se quedan dentro de las zonas seguras (**Ver › Zonas seguras**, en la barra de
   estado).
7. Durante cada título que tiene un menú emergente, **P** lo abre, sus botones hacen lo que dicen, y uno de
   ellos lleva de vuelta al menú principal.

La simulación no reproduce los vídeos (un [vídeo de fondo](06-menus.md#un-vídeo-de-fondo) muestra su primera
imagen), ni la música de los menús, ni los subtítulos, y no puede saber cómo se comportará un reproductor
concreto. Parte del menú abierto, así que tampoco reproduce el título que inicia el disco
([Vídeos y títulos](05-videos-and-titles.md#reproducción)). Ver el disco grabado en tu reproductor sigue siendo
la prueba final.

Siguiente: [Crear el disco](09-making-the-disc.md).
