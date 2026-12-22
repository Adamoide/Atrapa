# Atrapa

Programa gratuito para Windows que descarga vídeos y música de Internet. Está en español y no tiene anuncios ni versión de pago.

## Que hace

- Descargar vídeos, listas y canales en la calidad que elijas
- Guardar solo el audio en MP3 y otros formatos
- Descargar varios a la vez, pausar y reanudar
- Copiar un enlace y descargarlo desde un aviso en la pantalla
- Convertir, recortar y comprimir tus archivos
- Seguir canales y saber cuándo publican algo nuevo

## Cómo instalarlo

1. Entra en **Releases**, a la derecha de esta página.
2. Descarga la última versión y ábrela.
3. Pulsa **Instalar**.

Windows puede mostrar un aviso azul porque el programa es nuevo y no está firmado. Si lo has descargado desde esta página, pulsa **Más información** y después **Ejecutar de todas formas**.

## Uso responsable

Descarga solo contenido tuyo, libre o que tengas permiso para guardar. Atrapa no descarga contenido protegido con DRM.

## Firma de código

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

El instalador y los archivos de cada versión se compilan automáticamente en GitHub a partir del código de este repositorio y se firman con el certificado de SignPath Foundation. Solo se firma lo que sale de aquí.

- **Autores y revisores del código:** [Adam (aratio-nipido)](https://github.com/aratio-nipido)
- **Quién aprueba cada firma:** [Adam (aratio-nipido)](https://github.com/aratio-nipido)

### Privacidad

Atrapa no envía tu nombre, tus enlaces ni tus descargas. Solo se conecta a Internet para lo que tú le pides (las páginas y enlaces que descargas o abres) y, además:

- consulta GitHub para saber si hay una versión nueva de Atrapa (se puede desactivar en Ajustes);
- actualiza su motor de descargas, yt-dlp, desde PyPI;
- **solo si aceptas**, cuenta este equipo de forma anónima;
- **solo si pulsas «Enviar a Adam»**, manda el informe de un error, tu opinión o el motivo por el que la desinstalas.

**Cómo funciona el recuento.** La primera vez que se abre, Atrapa pregunta si quieres contar este equipo. Si dices que sí, descarga de [GitHub](https://github.com/aratio-nipido/Atrapa/releases/tag/recuento) un archivo mínimo una vez al empezar y otro una vez al mes. GitHub suma esas descargas y Adam solo ve el total. No hay ningún identificador, ni se envía nada sobre ti o tus descargas. Sirve para saber en cuántos equipos se usa Atrapa. Si dices que no, no se descarga nada, y puedes cambiarlo cuando quieras en **Ajustes > Acerca de**.

**Cómo funcionan los informes de errores.** Cuando algo falla, Atrapa propone enviarle el error a Adam y enseña el texto exacto. Lleva la versión de Atrapa y de Windows, el mensaje del error, en qué parte del programa ha pasado, el sitio (por ejemplo, youtube.com, pero no el enlace) y lo que tú quieras escribir. No lleva tu nombre, tus enlaces ni tus archivos. Llega a un buzón privado de Adam en Google Apps Script, donde Adam lo borra al arreglar el fallo. Si no pulsas Enviar, no sale nada de tu equipo. Se puede quitar en **Ajustes > Acerca de**. Si das tu opinión o cuentas por qué desinstalas Atrapa, llega al mismo buzón solo lo que elijas y escribas, con la versión de Atrapa.

Como en cualquier conexión, GitHub y PyPI reciben tu dirección IP y la tratan según sus políticas de privacidad ([GitHub](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement), [PyPI](https://policies.python.org/pypi.org/Privacy-Notice/)), y Google la recibe si envías algo a Adam ([Google](https://policies.google.com/privacy)). Adam no la recibe.

### Code signing policy (English)

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- Committers and reviewers: [aratio-nipido](https://github.com/aratio-nipido)
- Approvers: [aratio-nipido](https://github.com/aratio-nipido)

Privacy policy: This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. The automatic connections are an update check against this repository's GitHub releases (can be turned off in Settings), updating the bundled yt-dlp download engine from PyPI and, only if the user agrees when asked on first run, an anonymous installation count: Atrapa downloads a tiny file from this repository's GitHub releases once at the start and once a month, and GitHub's download counter adds one. When something fails, the program offers to send an error report to the developer (a private Google Apps Script inbox); the exact text is shown and nothing is sent unless the user clicks Send. It contains the program and Windows versions, the error message, where it happened, the site's domain and an optional note. The same inbox receives an opinion or an uninstall reason, only if the user writes one and clicks Send. No identifier or personal data is sent by the program, it can be turned off in Settings, and declining means nothing is downloaded.

## Licencia

El código de Atrapa se publica bajo la licencia [GNU GPL v3](LICENSE). El instalador incluye además programas de otros autores, cada uno con su propia licencia, que se copian en la carpeta `licencias`: Python (PSF), Qt para Python / PySide6 (LGPL v3), yt-dlp (Unlicense), Deno o QuickJS (MIT) y FFmpeg (GPL).

Desarrollado por Adam.
