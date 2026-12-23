# 2. Instalar BDStyler

La instalación tiene dos partes: **BDStyler** en sí y, después, **ffmpeg**, el programa de vídeo libre que
BDStyler usa y que no viene incluido.

## Descargar BDStyler

Abre la [última versión](https://github.com/pprriieeuurr/BDStyler/releases/latest) y, en **Assets**,
descarga el archivo que corresponde a tu ordenador:

| Tu ordenador | Instalador (recomendado) | Portable (nada que instalar) |
|---|---|---|
| Windows 10 (1809 o posterior) u 11, la mayoría de los PC (x64) | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 en Arm (PC Snapdragon…) | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| Mac con chip de Apple (M1 y posteriores), macOS 13 o posterior | `BDStyler-<version>-macos-arm64.dmg` | |
| Mac con procesador Intel, macOS 13 o posterior | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64: Ubuntu 22.04 o Debian 12, o posteriores | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64: Ubuntu 24.04 o Debian 13, o posteriores | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |
| Android 8 o posterior (arm64) | `BDStyler-<version>-android-arm64.apk` | consulta [BDStyler en Android](12-android.md) |

`<version>` es el número de la versión, como `1.0.0` o `2.0.0b1` (que el nombre del paquete Debian escribe
`2.0.0.b1`). ¿No sabes qué Windows tienes? Abre **Configuración › Sistema › Información**: «Tipo de
sistema» indica «procesador basado en x64» o «procesador basado en ARM».

> [!NOTE]
> **¿Vienes de la versión 1?** La versión 2.0 se instala encima de ella, la sustituye y conserva sus
> preferencias. Un proyecto que guardes con ella tiene un formato más reciente de lo que la versión 1
> sabe leer: guarda una copia de los proyectos que aún quieras abrir allí.

> [!TIP]
> `SHA256SUMS.txt`, en la misma lista, da una huella de cada archivo. Comprobarla es opcional; demuestra
> que el archivo descargado es el que se publicó. En Windows, en PowerShell:
> `Get-FileHash .\BDStyler-1.0.0-windows-x64-setup.exe` muestra la huella que hay que comparar.

## Windows

**Con el instalador**: haz doble clic en el archivo `…-setup.exe`. Pregunta si instalar BDStyler solo
para ti (sin derechos de administrador) o para todos los usuarios del ordenador, y si los proyectos
`.bdstyler` y las plantillas `.bdtemplate` deben abrirse con BDStyler. Después, BDStyler aparece en el
menú Inicio.

**Versión portable**: descomprime el archivo `…-portable.zip` donde quieras (una carpeta de tus
documentos, una memoria USB) y ejecuta `BDStyler.exe` en la carpeta descomprimida.

**«Windows protegió su PC»**: BDStyler no está firmado con un certificado de editor, que cuesta dinero
cada año. Por eso Windows SmartScreen te avisa la primera vez: haz clic en **Más información** y luego en
**Ejecutar de todas formas**.

**Control inteligente de aplicaciones**: en un ordenador donde está activado (Windows 11, **Seguridad de
Windows › Control de aplicaciones y navegador**), Windows rechaza los programas sin firmar y no ofrece
ninguna excepción. Entonces BDStyler solo se puede [instalar desde su código
fuente](../../../README.md#installation-from-source) (en inglés), lo que requiere Python.

## macOS

Abre el archivo `.dmg` y arrastra **BDStyler** a **Aplicaciones**. La primera vez que lo abras, macOS se
niega («Apple no ha podido verificar…»): abre **Ajustes del Sistema › Privacidad y seguridad**, baja hasta
el mensaje sobre BDStyler y haz clic en **Abrir igualmente**. Solo hay que hacerlo una vez.

## Linux

**Debian, Ubuntu y sus derivadas**: en un terminal, en la carpeta del archivo descargado:

```bash
sudo apt install ./bdstyler_1.0.0_amd64.deb ffmpeg
```

Esto instala BDStyler, con su entrada en el menú de aplicaciones, los comandos `bdstyler` y `bdstyler-cli`,
y ffmpeg. Después, tu gestor de archivos abre los archivos `.bdstyler` y `.bdtemplate` con BDStyler.

**Otras distribuciones**: descomprime el archivo `.tar.gz` y ejecuta `BDStyler/BDStyler`. El programa usa
las bibliotecas gráficas de tu escritorio (OpenGL, EGL, X11 o Wayland).

> [!WARNING]
> **En un Linux reciente, un paso más.** En la mayoría de los sistemas más recientes que Ubuntu 22.04 y
> Debian 12 (Ubuntu 24.04, Linux Mint 22, Debian 13, Fedora, Arch…), BDStyler no puede usar el ffmpeg del
> sistema, porque le pasa sus propias bibliotecas, que son más antiguas. Los vídeos se quedan en **? sin
> analizar**, y el botón **Comprobar** de las preferencias responde, por ejemplo, **✗ ffmpeg: ha fallado
> (código 1)**. Mientras llega una versión que corrija este defecto, copia este comando, pégalo en un
> terminal y pulsa **Intro**:
>
> ```bash
> mkdir -p ~/bdstyler-ffmpeg; printf '#!/bin/sh\nunset LD_LIBRARY_PATH\nexec /usr/bin/${0##*/} "$@"\n' | tee ~/bdstyler-ffmpeg/ffmpeg > ~/bdstyler-ffmpeg/ffprobe; chmod +x ~/bdstyler-ffmpeg/*
> ```
>
> El comando crea en tu carpeta personal una carpeta llamada `bdstyler-ffmpeg`, con dos pequeños archivos
> que inician el ffmpeg del sistema sin las bibliotecas de BDStyler. Después, elige esa carpeta en las
> preferencias, como explica [Indicar a BDStyler dónde está ffmpeg](#indicar-a-bdstyler-dónde-está-ffmpeg).
> Si ya has añadido vídeos, selecciona cada título y haz clic en **Volver a analizar** en la pestaña
> **Título**. En un ordenador Arm, Ubuntu 24.04 a 26.04, Debian 13 y Fedora 45 no necesitan este paso; donde
> no hace falta, no cambia nada.

## Instalar ffmpeg

BDStyler necesita **ffmpeg** y **ffprobe** (vienen juntos), compilados con el codificador **libx264**.
Las versiones habituales lo tienen.

### En Windows

Lo más sencillo, si tu Windows tiene **winget** (Windows 11 y los Windows 10 recientes lo tienen): abre
**PowerShell** o el **Terminal** y escribe:

```powershell
winget install Gyan.FFmpeg
```

Si no, descarga una versión ya preparada desde la [página de descargas de
ffmpeg](https://ffmpeg.org/download.html) (apartado «Windows EXE Files»), por ejemplo un archivo zip
«release essentials» o «full», y descomprímelo en una carpeta que vaya a quedarse, como `C:\ffmpeg`. En
Windows en Arm también funciona una versión x64: Windows la ejecuta mediante emulación.

### En macOS

Con [Homebrew](https://brew.sh): `brew install ffmpeg`. Los programas que se inician desde el Dock no ven
las carpetas del Terminal: indica a BDStyler dónde está ffmpeg (apartado siguiente): `/opt/homebrew/bin`
en un Mac con chip de Apple, `/usr/local/bin` en un Mac Intel. En la ventana para elegir la carpeta,
**Cmd+Mayús+G** permite escribir la ruta.

### En Linux

El comando indicado más arriba, en el apartado [Linux](#linux), instala ffmpeg junto con BDStyler. Si no:
`sudo apt install ffmpeg`, o el paquete de tu distribución. En un Linux reciente también hace falta el paso
adicional que se describe allí. En Fedora, usa el [ffmpeg completo de RPM
Fusion](https://rpmfusion.org/Howto/Multimedia): el paquete de Fedora, `ffmpeg-free`, no tiene libx264.

### Indicar a BDStyler dónde está ffmpeg

Si ffmpeg está «en el PATH» (la lista de carpetas donde el sistema busca los programas, de lo que se
encargan winget y apt), BDStyler lo encuentra solo. Si no, o para asegurarte:

1. Inicia BDStyler y abre **Archivo › Preferencias**.
2. En **Carpeta de ffmpeg y ffprobe**, haz clic en **Examinar…** y elige la carpeta que contiene `ffmpeg`
   (`ffmpeg.exe` en Windows). Basta con la carpeta de un archivo descomprimido: BDStyler mira por sí solo
   en su carpeta `bin`.
3. Haz clic en **Comprobar**. Deberías leer dos líneas que empiezan por ✓, como
   **✓ ffmpeg, con libx264 — C:\ffmpeg\bin\ffmpeg.exe**. Una línea que empieza por ✗ dice qué falla.
4. Haz clic en **Aceptar**.

Dejar el campo vacío significa: usar el ffmpeg del PATH.

> [!NOTE]
> El **diagnóstico** de un disco ([Crear el disco](09-making-the-disc.md#comprobar-el-disco)) también
> puede abrir el disco con **libbluray**, la biblioteca que usan muchos reproductores y VLC, si el
> ffprobe que has instalado la incluye (muchas versiones completas la incluyen). Si no, el diagnóstico lo
> indica y hace todo lo demás.

## El primer inicio

La primera vez que se inicia, BDStyler muestra su [vista Archivo](04-the-window.md#la-vista-archivo): una
página **Inicio** con las primeras plantillas y, más adelante, tus proyectos recientes.
[Tu primer disco](03-first-disc.md) empieza ahí.

Las **Preferencias** (**Archivo › Preferencias**) contienen además:

* **Apariencia**: **Según el sistema** (por defecto), que adopta el modo claro u oscuro del sistema y
  cambia con él, **Oscuro** o **Claro**. **Ver › Apariencia**, abajo en la ventana, también la cambia.
* **Color principal**: el color de la propia ventana de BDStyler, nunca el de tu disco: se ofrecen ocho, y
  **Otro…** acepta cualquier otro. **Ver › Color principal**, abajo en la ventana, también lo cambia.
* **Usar la barra de título del sistema** (solo en Windows): conserva la barra de título de Windows en
  lugar de la que dibuja BDStyler. Se aplica la próxima vez que inicies BDStyler.
* **Idioma de la interfaz**: **Automático (idioma del sistema)**, inglés, francés, alemán, español o
  italiano. El nuevo idioma se aplica la próxima vez que inicies BDStyler.

## Actualizar y desinstalar

**Actualizar**: **Última versión en línea**, en la página **Ayuda** de la vista Archivo, abre la página de
la versión más reciente; compara su número con la versión que figura en esa misma página **Ayuda**. BDStyler
nunca lo comprueba solo, porque nunca se conecta a la red. Instala la nueva versión encima de la anterior:
tus preferencias, tus plantillas y tus proyectos se conservan.

**Desinstalar**: como cualquier programa de tu sistema (en Windows: **Configuración › Aplicaciones**).
BDStyler guarda sus preferencias, su registro y tus plantillas en una carpeta propia, que la
desinstalación deja en su sitio:

| Sistema | Carpeta |
|---|---|
| Windows | `%APPDATA%\BDStyler` (escríbelo en la barra de direcciones del Explorador de archivos) |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler` |

Bórrala también si no quieres dejar ningún rastro. Tus proyectos y tus discos están donde los guardaste.

Siguiente: [Tu primer disco, paso a paso](03-first-disc.md).
