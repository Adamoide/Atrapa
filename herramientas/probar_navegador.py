"""Prueba automática del navegador integrado (la usa GitHub Actions, en Windows).

Uso:  python herramientas/probar_navegador.py CARPETA_DE_ATRAPA [CARPETA_CAPTURAS]
Abre Atrapa, entra en el Navegador y comprueba con el motor de Edge de verdad que:
la página de inicio sale, se puede ir a una web, se pasa a HTTPS, se bloquean anuncios y se leen las cookies.
Guarda capturas de pantalla para poder ver cómo queda.
"""
import faulthandler, sys, time
from pathlib import Path

faulthandler.dump_traceback_later(240, exit=True)
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
shots = Path(sys.argv[2] if len(sys.argv) > 2 else "capturas")
shots.mkdir(parents=True, exist_ok=True)

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

app = QApplication([])
from atrapa import ui, webview

version = webview.runtime()
print("Motor WebView2:", version or "NO INSTALADO")
assert version, "Este Windows no tiene el motor WebView2"


def wait(cond, secs, what):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return
        loop = QEventLoop()
        QTimer.singleShot(100, loop.quit)
        loop.exec()
    sys.exit(f"FALLO: {what} (tras {secs} s)")


def shot(name):
    end = time.time() + 1.5                    # deja que termine de pintarse
    while time.time() < end:
        app.processEvents()
        time.sleep(.05)
    pic = w.screen().grabWindow(0, w.x(), w.y(), w.frameGeometry().width(), w.frameGeometry().height())
    pic.save(str(shots / f"{name}.png"))
    print("Captura:", shots / f"{name}.png")


w = ui.Window()
w.resize(1280, 800)
w.show()
w.goto("navegador")
b = w.pages["navegador"]
wait(lambda: b.view is not None, 60, "el navegador no llegó a abrirse")
print("Navegador abierto")
wait(lambda: b.web.title() == "Atrapa", 20, "no sale la página de inicio")
print("Página de inicio OK")
shot("navegador-inicio")

# Una web de verdad, pedida con http:// para ver que se pasa a https://
b.addr.setText("http://example.com")
b.nav()
wait(lambda: b.web.url().startswith("https://example.com"), 30, "no se abrió example.com con HTTPS")
wait(lambda: "Example" in b.web.title(), 30, "example.com no terminó de cargar")
assert b.addr.text().startswith("https://example.com"), b.addr.text()
print("Web y HTTPS OK:", b.web.url())
shot("navegador-web")

# Un anuncio dentro de una página: tiene que bloquearse
before = b.blocked
b.web.html('<!doctype html><title>anuncio</title><img src="https://securepubads.g.doubleclick.net/pagead/x.gif">')
wait(lambda: b.blocked > before, 20, "no se bloqueó el anuncio")
print("Bloqueo de anuncios OK")

# Las cookies se pueden leer (para usar la sesión del navegador en las descargas)
got = []
b.web.cookies(lambda c: got.append(c))
wait(lambda: got, 20, "no llegaron las cookies")
print("Cookies OK:", len(got[0]))

# Vuelta a la página de inicio con el tema claro
w.swap_theme()
b.go_home()
wait(lambda: b.web.title() == "Atrapa", 20, "no vuelve la página de inicio")
shot("navegador-inicio-claro")
w.swap_theme()

b.web.close_engine()
print("Navegador OK")
