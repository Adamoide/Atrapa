"""Deja en site-packages solo lo que usa Atrapa y aparta el navegador en su propio paquete.

Uso:  python herramientas/preparar.py CARPETA_SITE_PACKAGES CARPETA_SALIDA RUNTIME
  - Quita de PySide6 todo lo que Atrapa no usa (Qt Quick 3D, Designer, ejemplos, PDF...).
  - Saca el navegador integrado (Qt WebEngine, ~240 MB) a CARPETA_SALIDA/Atrapa-navegador.zip:
    no va en el instalador, Atrapa lo descarga la primera vez que se abre la pestaña Navegador (atrapa/extra.py).
"""
import json, re, shutil, sys, zipfile
from pathlib import Path

# Lo que usa Atrapa sin el navegador: ventanas, SVG, red y el reproductor (Qt Multimedia, con su propio FFmpeg).
# qoffscreen (100 KB) es para la prueba automática: sin él Qt se para con un aviso de Windows y la prueba se cuelga.
BASE = """__init__.py _config.py _git_pyside_version.py pyside6.abi3.dll
Qt6Core.dll Qt6Gui.dll Qt6Widgets.dll Qt6Svg.dll Qt6Network.dll Qt6Multimedia.dll Qt6MultimediaWidgets.dll
QtCore.pyd QtGui.pyd QtWidgets.pyd QtSvg.pyd QtNetwork.pyd QtMultimedia.pyd QtMultimediaWidgets.pyd
avcodec-*.dll avformat-*.dll avutil-*.dll swresample-*.dll swscale-*.dll
msvcp140.dll msvcp140_1.dll msvcp140_2.dll vcruntime140.dll vcruntime140_1.dll
support/** plugins/platforms/qwindows.dll plugins/platforms/qoffscreen.dll plugins/styles/qmodernwindowsstyle.dll plugins/iconengines/qsvgicon.dll
plugins/imageformats/qjpeg.dll plugins/imageformats/qsvg.dll plugins/imageformats/qico.dll plugins/imageformats/qgif.dll
plugins/imageformats/qwebp.dll plugins/multimedia/** plugins/networkinformation/** plugins/tls/qschannelbackend.dll
plugins/tls/qcertonlybackend.dll translations/qt_es.qm translations/qtbase_es.qm translations/qtmultimedia_es.qm""".split()

# El navegador: Qt WebEngine y lo que necesita (Qt Quick/QML, WebChannel, impresión, posición).
BROWSER = """Qt6WebEngineCore.dll Qt6WebEngineWidgets.dll QtWebEngineCore.pyd QtWebEngineWidgets.pyd QtWebEngineProcess.exe
Qt6WebChannel.dll QtWebChannel.pyd Qt6PrintSupport.dll QtPrintSupport.pyd Qt6Positioning.dll Qt6OpenGL.dll
Qt6Qml.dll Qt6QmlMeta.dll Qt6QmlModels.dll Qt6QmlWorkerScript.dll Qt6Quick.dll Qt6QuickWidgets.dll
resources/icudtl.dat resources/v8_context_snapshot.bin resources/qtwebengine_resources.pak
resources/qtwebengine_resources_100p.pak resources/qtwebengine_resources_200p.pak
translations/qtwebengine_es.qm translations/qtwebengine_locales/es.pak translations/qtwebengine_locales/en-US.pak""".split()

# Ni en el instalador ni en el navegador.
JUNK = ["bin", "share", "pip/_vendor/distlib/*.exe", "**/__pycache__"]


def match(rel, patterns):
    for p in patterns:
        rx = re.escape(p).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
        if re.fullmatch(rx, rel):
            return True
    return False


def main(site, out, runtime):
    site, out = Path(site), Path(out)
    qt = site / "PySide6"
    version = re.search(r'__version__ = "([^"]+)"', (qt / "__init__.py").read_text("utf-8"))
    if not version:
        version = re.search(r"version = \"([^\"]+)\"", (qt / "_config.py").read_text("utf-8"))
    version = version[1]
    files = sorted(p for p in qt.rglob("*") if p.is_file())
    rels = {p: p.relative_to(qt).as_posix() for p in files}
    browser = [p for p in files if match(rels[p], BROWSER)]
    keep = [p for p in files if match(rels[p], BASE)]
    for need in BASE + BROWSER:
        if "*" not in need and not (qt / need).exists():
            sys.exit(f"Falta {need} en PySide6 {version}: revisa las listas de herramientas/preparar.py")
    size = lambda ps: sum(p.stat().st_size for p in ps) / 1e6
    kept_mb, browser_mb = size(keep), size(browser)
    out.mkdir(parents=True, exist_ok=True)
    zpath = out / "Atrapa-navegador.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("navegador.json", json.dumps({"runtime": runtime, "qt": version}))
        for p in browser:
            z.write(p, "PySide6/" + rels[p])
    gone = 0
    for p in files:
        if p not in keep:
            gone += p.stat().st_size
            p.unlink()
    for d in sorted((d for d in qt.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)):
        if not any(d.iterdir()):
            d.rmdir()
    for pattern in JUNK:
        for p in list(site.glob(pattern)):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    print(f"PySide6 {version}: se queda {kept_mb:.1f} MB, navegador {browser_mb:.1f} MB "
          f"(zip {zpath.stat().st_size / 1e6:.1f} MB), fuera {gone / 1e6 - browser_mb:.1f} MB más")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
