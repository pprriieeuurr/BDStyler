# 10. Grabar

Grabar escribe la imagen ISO en un disco virgen. BDStyler la graba por sí mismo, comprueba el disco
volviendo a leerlo entero y lo expulsa.

> [!IMPORTANT]
> La grabación de BDStyler se ha probado en **Windows**, con **una sola** grabadora (una LG BU40N externa
> USB) y discos de 25 GB. En macOS y Linux nunca se ha probado con una grabadora real: ahí quizá
> prefieras [la herramienta de grabación de tu sistema](#con-otro-programa).

## Qué disco comprar

| Disco | Se escribe | Sirve para |
|---|---|---|
| **BD-R** 25 GB | una vez, para siempre | el disco final: el más barato, lo leen todos los reproductores Blu-ray |
| **BD-RE** 25 GB | una y otra vez (primero se borra) | las pruebas: grabar, ver, corregir, volver a grabar en el mismo disco |
| BD-R o BD-RE de 50 GB («DL», dos capas) | | vídeos largos; BDStyler todavía no ha grabado ninguno |

* **Empieza con un BD-RE** mientras aprendes: un error no cuesta nada.
* Prefiere los BD-R normales a los «LTH» (que se venden más baratos, «Low To High»): algunos reproductores
  no los leen.
* Los discos con los que se ha probado BDStyler llevan el código de soporte `CMCMAG-BA5` (BD-R de 25 GB)
  y su equivalente BD-RE, fabricados por CMC Magnetics y vendidos con varias marcas.

## La grabadora

Cualquier grabadora de Blu-ray (una «unidad BD-RE», interna o USB) debería servir; una grabadora de DVD
no puede grabar Blu-ray.

* Conecta una grabadora USB directamente al ordenador, no a través de un concentrador (hub), y con su
  propia fuente de alimentación si la tiene.
* En un portátil, conecta el cargador y asegúrate de que el ordenador no entrará en suspensión durante la
  grabación.

## La ventana Grabar el disco

Ábrela con **Grabar el disco…** al final de una compilación, con **Disco › Grabar**, o con **Archivo ›
Grabar una imagen ISO** para grabar una imagen hecha antes.

![La ventana Grabar el disco durante la escritura: la grabadora y su BD-R virgen, la velocidad, la comprobación y la expulsión, el avance y el registro](../../images/burn-dialog.png)

* **Imagen**: la imagen ISO que se va a grabar, y su tamaño.
* **Grabadora**: las grabadoras del ordenador. **Actualizar** vuelve a buscarlas, por ejemplo después de
  conectar una.
* **Disco**: lo que contiene la grabadora elegida, examinado cada dos segundos: pon un disco y la ventana
  lo ve sola. Dice si el disco se puede grabar y, si no, por qué.
* **Velocidad**: **Automática** es la velocidad más rápida hasta 2×, la más segura. Las demás son las que
  la grabadora anuncia para ese disco.
* **Comprobar el disco después de la grabación**: el disco se vuelve a leer entero y se compara con la
  imagen, byte a byte. Déjalo: es la única prueba de que el disco está bien.
* **Expulsar el disco al final**.

Haz clic en **Grabar**. BDStyler toma la grabadora (los demás programas no pueden usarla mientras tanto),
escribe la imagen, cierra un BD-R, vuelve a leer todo el disco y lo expulsa.

* El primer megabyte puede tardar medio minuto: la grabadora ajusta su láser al disco.
* A 2×, un BD-R de 25 GB lleno tarda unos 45 minutos en escribirse, y después la comprobación lo vuelve a
  leer. Un BD-RE se escribe más o menos a la mitad de velocidad.
* **Detener la grabación** la detiene. Un BD-R cuya escritura había empezado se pierde; un BD-RE se puede
  volver a grabar.
* BDStyler se niega a cerrarse mientras se graba un disco.

La ventana termina con **Terminado.**, **Error.** (y el motivo, en el registro) o **Detenido.**. **Grabar
otro disco** vuelve a grabar la misma imagen en un disco nuevo.

### Un BD-RE

* Un BD-RE nuevo primero se **formatea**, rápidamente, y luego se graba.
* Un BD-RE que contiene algo solo se borra con tu acuerdo: BDStyler pregunta **¿Borrar el disco?**,
  indicando lo que contiene el disco.

### Por qué 2×

Las grabadoras anuncian velocidades de 4×, 6× o más. Con la grabadora y los discos con los que se ha
probado BDStyler, la velocidad máxima (6×) cerraba mal los discos, y tres BD-R a los que se pidió 4×
fueron rechazados en su primerísimo sector y se perdieron. Por eso, desde la versión 1.0, BDStyler graba
como mucho a 2×, salvo que elijas otra velocidad. Elige una más alta solo si sabes que tus discos y tu
grabadora la soportan.

## Con otro programa

* **Herramienta del sistema…**, en la ventana, abre la herramienta de grabación de tu sistema con la
  imagen: la **Grabadora de imágenes de disco de Windows** en Windows, **Brasero**, **K3b** o **Xfburn**
  en Linux y, en macOS, una ventana del Terminal que graba en cuanto hay un disco en la unidad (BDStyler
  pregunta antes). Después sigues la grabación en esa herramienta.
* Cualquier programa de grabación que grabe imágenes ISO en discos Blu-ray también sirve: la imagen ISO
  es una imagen estándar.

## Después de grabar

* **Escribe en el disco** con un rotulador hecho para discos. No le pegues una etiqueta de papel: puede
  desequilibrar el disco en el reproductor.
* **Pruébalo en tu reproductor** antes de grabar copias: los menús, cada botón, los capítulos, los
  idiomas, los subtítulos, la tecla **Top Menu**.
* **Cuenta al proyecto BDStyler cómo ha ido**, bien o mal, con la marca y el modelo del reproductor:
  consulta [Obtener ayuda](11-troubleshooting.md#obtener-ayuda). Cada informe sobre un reproductor nuevo
  ayuda.

Siguiente: [Cuando algo va mal](11-troubleshooting.md).
