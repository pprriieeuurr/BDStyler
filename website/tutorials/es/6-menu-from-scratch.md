+++
title = "Un menú desde cero"
summary = "Una página vacía, una imagen, botones con tres estados y las flechas del mando a distancia."
goal = "Un menú dibujado por ti del primer píxel al último, con cuatro botones perfectamente alineados."
minutes = 30
needs = [
    "BDStyler, [instalado](page:download) con ffmpeg",
    "Una imagen de 1920 × 1080 píxeles o más",
    "Cuatro vídeos",
]
cover = "menu-from-scratch"
+++

Las plantillas ahorran tiempo, pero una página vacía enseña más. Cuando acabes este tutorial, los menús no tendrán secretos para ti.

## 1. Abre un proyecto vacío

1. Haz clic en **Todas las plantillas** (si hay un proyecto abierto, haz clic antes en **Archivo**), elige **Proyecto vacío** y haz clic en **Crear el proyecto**.
2. Haz clic en **Añadir vídeos** y elige las cuatro películas. Se añaden por orden de nombre: `1 - Primavera`, `2 - Verano`, `3 - Otoño`, `4 - Invierno`.
3. Guarda con **Ctrl+S**.

El disco tiene un menú, y en ese menú no hay nada.

## 2. Muestra las zonas seguras

Algunos televisores cortan los bordes de la imagen. Haz clic en **Ver**, abajo en la ventana, y luego en **Zonas seguras**: aparecen dos marcos. Mantén los botones dentro del grande y los textos dentro del pequeño. Los marcos solo están ahí para ayudarte: no van al disco.

## 3. Elige el fondo

Haz clic en **Fondo**, la última fila de las capas, a la izquierda. En **Tipo**, elige **Imagen fija**. Después, haz clic en el botón **…** y busca tu imagen.

Si no tiene la forma de un televisor, **Ajuste** decide qué se hace: **Rellenar (recortar)** llena la pantalla y corta lo que sobra.

## 4. Escribe el título

1. Pulsa **T**: aparece un texto en el centro del menú, ya seleccionado.
2. Escribe el título en **Contenido** y luego su posición: **X** 160, **Y** 300, ancho 1600, alto 160.
3. En la pestaña **Estilo**, elige un **Tamaño** de 120 y **Centrado** como **Alineación**, y marca **Sombra**.

![El título sobre la imagen, con su tamaño, su alineación y su sombra](menu-from-scratch-title)

El menú mide 1920 × 1080 píxeles, y **X** e **Y** se cuentan desde su esquina superior izquierda. Aquí quedan 160 píxeles a cada lado: el título está en el centro.

## 5. Pon una franja oscura detrás de los botones

Los botones se leen mejor sobre un fondo liso.

1. Haz clic en **Forma**, en la barra de herramientas, y luego en **Rectángulo**, en la lista: aparece un rectángulo.
2. En la pestaña **Propiedades**, dale todo el ancho: **X** 0, **Y** 760, ancho 1920, alto 200.
3. En la pestaña **Estilo**, elige un **Relleno** muy oscuro y baja la opacidad del color hasta un 70 % más o menos, para que se siga viendo la imagen que hay detrás. Si la ventana de los colores tiene un «Canal alfa» en lugar de una opacidad, escribe ahí 180. Pon **Radio de las esquinas** a 0.
4. De vuelta en la pestaña **Propiedades**, marca **Bloqueado**: así no moverás la franja sin querer con el ratón.

## 6. Haz el primer botón

1. Pulsa **B**: aparece un botón.
2. Escribe «Primavera» en **Etiqueta** y luego su posición: **X** 140, **Y** 810, ancho 370, alto 100.
3. En la pestaña **Estilo**, **Apariencia (3 estados)** reúne los tres aspectos del botón. **Normal** es el botón en reposo, **Seleccionado** es aquel en el que está el espectador y **Activado** es el botón en el momento en que se pulsa.

![El primer botón en su franja, con los colores de sus tres estados](menu-from-scratch-button)

Tómate tu tiempo aquí: los otros botones serán copias de este.

## 7. Cópialo y alinéalo todo

1. Pulsa **Ctrl+D**: aparece una copia, un poco desplazada. Haz doble clic en ella y escribe su etiqueta, «Verano». Repítelo para «Otoño» e «Invierno».
2. «Invierno» sigue seleccionado: ponle una **X** de 1410. Así quedan 140 píxeles a la derecha, los mismos que a la izquierda de «Primavera». Los otros pueden quedarse donde están.
3. Selecciona los cuatro botones en las capas, a la izquierda: haz clic en el primero y luego, con **Mayús** pulsada, en el cuarto.
4. Haz clic en **Alinear**, en la barra de herramientas, y luego en **Alinear arriba**.
5. Haz clic otra vez en **Alinear** y luego en **Distribuir horizontalmente**: ahora los cuatro botones están a la misma distancia unos de otros.

![La lista del botón Alinear, con los cuatro botones seleccionados](menu-from-scratch-align)

El primer botón y el último no se mueven hacia los lados: ellos marcan dónde empieza la fila y dónde termina.

## 8. Decide qué hace cada botón

Haz clic en «Primavera». En la pestaña **Propiedades**, en **Acciones al validar**, haz clic en **+**, elige **Reproducir un título** y luego «1 - Primavera». Haz lo mismo con los otros tres.

Cuando termina cada película, el disco vuelve a este menú. Eso se decide en **Al final**, en la pestaña **Título** de cada vídeo.

## 9. Traza el camino de las flechas

1. Abre la pestaña **Navegación** y haz clic en **Calcular la navegación del menú**.
2. Haz clic en «Primavera»: **Seleccionado al abrir el menú** ya está marcado, porque es el primer botón del menú. Para empezar en otro botón, haz clic en ese y marca la misma casilla.
3. Haz clic en **Ver**, abajo en la ventana, y luego en **Enlaces de navegación**, para ver el camino de un botón al siguiente.

![Los enlaces entre los cuatro botones](menu-from-scratch-arrows)

**(ninguno)** significa que esa flecha no lleva a ningún sitio. Aquí es lo normal: «Primavera» no tiene ningún botón encima, ni debajo, ni a la izquierda.

## 10. Prueba tu menú

Pulsa **F5**. «Primavera» está resaltado, las flechas van de una estación a la siguiente, **Intro** inicia una película y **Fin** te devuelve al menú. Tu menú funciona.

## ¿Y ahora qué?

- [Varios idiomas](tutorial:languages) añade un menú, y un botón que lleva a él.
- [Grabar sin tirar discos](tutorial:test-disc), para ver tu menú en el televisor.
- [Los menús](guide:06-menus) en la guía del usuario: cuadrícula, guías, grupos, capas.
