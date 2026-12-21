"""Recuento anónimo de equipos: pregunta una vez y, solo si la persona acepta, suma este equipo.

No hay servidor propio ni identificador. Sumar es descargar un archivo mínimo de la versión «recuento» de GitHub,
que lleva la cuenta de las descargas de cada archivo (los crea .github/workflows/recuento.yml):
- instalaciones.txt: una vez por equipo;
- activos-AAAA-MM.txt: una vez al mes.
Aquí se guarda solo la respuesta, si ya se contó y el último mes contado. Si algo falla, se intenta más tarde.
"""
import datetime
from .widgets import *

BASE = f"https://github.com/{core.REPO}/releases/download/recuento/"


def mes():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m")


def pendiente(s):
    """El archivo que toca pedir, o None si no hay nada que contar (o no se ha aceptado)."""
    if s["recuento"] != "si":
        return None
    if not s["recuento_alta"]:
        return "instalaciones.txt"
    return None if s["recuento_mes"] == mes() else f"activos-{mes()}.txt"


def apuntar(s, archivo):
    if archivo == "instalaciones.txt":
        s.put("recuento_alta", True)
    else:
        s.put("recuento_mes", archivo[len("activos-"):-len(".txt")])


class Recuento(QObject):
    def __init__(self, app, wait=15000):
        super().__init__(app)
        self.app, self.net, self.rep = app, QNetworkAccessManager(self), None
        self.timer = QTimer(self, interval=6 * 3600 * 1000, timeout=self.check)
        self.timer.start()
        QTimer.singleShot(wait, self.check)

    def check(self):
        archivo = pendiente(self.app.s)
        if self.rep or not archivo:
            return
        rq = QNetworkRequest(QUrl(BASE + archivo))
        rq.setHeader(QNetworkRequest.UserAgentHeader, core.APP)
        rq.setTransferTimeout(30000)
        self.rep = self.net.get(rq)
        self.rep.finished.connect(lambda: self.answer(archivo))

    def answer(self, archivo):
        rep, self.rep = self.rep, None
        ok = rep.error() == QNetworkReply.NoError and rep.attribute(QNetworkRequest.HttpStatusCodeAttribute) == 200
        rep.deleteLater()
        if ok:
            apuntar(self.app.s, archivo)
            self.check()                      # tras contar la instalación, el mes


class Pregunta(QDialog):
    """Sí y No valen lo mismo: ninguno va destacado. Cerrar la ventana cuenta como No."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(tr('Contar este equipo'))
        self.setFixedWidth(500)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        v.addWidget(label(tr('¿Contamos este equipo?'), "h1", True))
        v.addWidget(label(tr('Así Adam puede saber en cuántos equipos se usa Atrapa. Es anónimo: no se envía tu nombre ni lo que descargas.'), None, True))
        v.addWidget(label(tr('Se cuenta una vez al empezar y una vez al mes, descargando un archivo mínimo de GitHub que solo suma uno. '
                             'GitHub recibe la dirección IP, como en cualquier conexión; Adam solo ve el total. '
                             'Puedes cambiarlo en Ajustes > Acerca de.'), "dim", True))
        self.no, self.yes = button(tr('No, gracias'), self.reject), button(tr('Sí, contar'), self.accept)
        for b in (self.no, self.yes):
            b.setAutoDefault(False)
        v.addLayout(row(None, self.no, self.yes))

    def showEvent(self, e):
        super().showEvent(e)
        self.setFixedHeight(self.layout().heightForWidth(self.width()))   # sin huecos: los textos partidos piden de más

    def done(self, r):
        self.app.s.put("recuento", "si" if r == QDialog.Accepted else "no")
        if r == QDialog.Accepted and getattr(self.app, "recuento", None):
            self.app.recuento.check()
        super().done(r)


def preguntar(app):
    """Enseña la pregunta si aún no se ha contestado. No bloquea: se puede seguir usando Atrapa."""
    if app.s["recuento"] or not app.isVisible() or any(isinstance(c, QDialog) and c.isVisible() for c in app.findChildren(QDialog)):
        return None
    dlg = Pregunta(app)
    dlg.show()
    dlg.raise_()
    return dlg
