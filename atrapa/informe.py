"""Informe de errores: cuando Atrapa falla, propone enviárselo a Adam. Solo se envía si la persona pulsa «Enviar».

Antes de enviar se ve el texto exacto. Se quitan los enlaces, las rutas, los nombres de archivo y el usuario de Windows.
Cada fallo se propone una vez por versión, así Adam sabe a cuántas personas les pasa y a nadie se le insiste.
Llega a un buzón privado de Adam (Google Apps Script); sin core.BUZON_ERRORES no se pregunta nada.
"""
import hashlib, json, platform, re, sys, time, traceback
from pathlib import Path
from .widgets import *

FICHA = core.DATA / "informes.json"
ESPERA = 120                              # segundos entre un aviso y otro: varios fallos seguidos no son varias ventanas


def limpia(t):
    """Quita lo personal de un texto técnico."""
    t = str(t)
    for casa in {str(Path.home()), Path.home().as_posix(), str(Path.home()).replace("\\", "\\\\")}:
        t = t.replace(casa, "~")
    t = re.sub(r"https?://\S+", "(enlace)", t)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "(correo)", t)
    t = re.sub(r"(['\"«])[^'\"»\n]*(?:[\\/]|\.\w{2,5})[^'\"»\n]*(['\"»])", r"\1(archivo)\2", t)      # lo que va entre comillas y parece un archivo
    t = re.sub(r"(?:[A-Za-z]:[\\/]|\\\\|~[\\/]|(?<![\w.])/(?=\w+/))[^\n:*?\"<>|]*", "(archivo)", t)   # y una ruta suelta, aunque lleve espacios
    return t


def resumen(tipo, valor, tb):
    """(línea que identifica el fallo, dónde ha pasado). Del código solo van archivo, línea y función, nunca los datos."""
    pasos = [f for f in traceback.extract_tb(tb) if Path(f.filename).parent.name == "atrapa"]
    linea = limpia("".join(traceback.format_exception_only(tipo, valor)).strip().split("\n")[-1])
    if pasos:
        linea += f" [{Path(pasos[-1].filename).name}, {pasos[-1].name}]"
    return linea[:200], "\n".join(f"{Path(f.filename).name}:{f.lineno} {f.name}" for f in pasos[-12:])


class Informe(QObject):
    fallo = Signal(str, str)              # también puede llegar desde otro hilo

    def __init__(self, app):
        super().__init__(app)
        self.app, self.net, self.ultimo = app, QNetworkAccessManager(self), 0
        self.fallo.connect(self.ofrece, Qt.QueuedConnection)
        try:
            d = json.loads(FICHA.read_text("utf-8"))
            self.vistos = [x for x in d["vistos"] if isinstance(x, str)] if d["version"] == core.VERSION else []
        except (OSError, ValueError, KeyError, TypeError):
            self.vistos = []

    def escucha(self):
        """Los fallos que nadie ha previsto. Se siguen apuntando en errores.log como siempre."""
        antes = sys.excepthook

        def gancho(tipo, valor, tb):
            antes(tipo, valor, tb)
            self.excepcion(valor, tb)
        sys.excepthook = gancho

    def excepcion(self, valor, tb=None):
        try:
            if isinstance(valor, Exception):
                self.fallo.emit(*resumen(type(valor), valor, tb or valor.__traceback__))
        except Exception:                 # avisar de un fallo no puede causar otro
            pass

    def tecnico(self, linea, detalle=""):
        """Fallos del motor o de ffmpeg: aquí el texto es suyo y puede llevar nombres."""
        self.fallo.emit(limpia(linea)[:200], detalle)

    def ofrece(self, linea, detalle=""):
        sello = hashlib.sha1(linea.encode("utf-8", "replace")).hexdigest()[:16]
        if (not core.BUZON_ERRORES or not self.app.s["informes"] or sello in self.vistos or not self.app.isVisible()
                or time.time() - self.ultimo < ESPERA or QApplication.activeModalWidget()
                or any(isinstance(c, QDialog) and c.isVisible() for c in self.app.findChildren(QDialog))):
            return None
        self.ultimo = time.time()
        self.vistos = [*self.vistos[-199:], sello]
        try:
            FICHA.write_text(json.dumps({"version": core.VERSION, "vistos": self.vistos}), "utf-8")
        except OSError:
            pass
        dlg = Aviso(self, linea, detalle)
        dlg.show()
        dlg.raise_()
        return dlg

    def envia(self, datos, listo):
        """listo(True) solo si el buzón contesta que lo ha guardado."""
        def pide(url, cuerpo=None, saltos=3):
            rq = QNetworkRequest(url)
            rq.setHeader(QNetworkRequest.UserAgentHeader, core.APP)
            rq.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.ManualRedirectPolicy)
            rq.setTransferTimeout(20000)
            if cuerpo is not None:
                rq.setHeader(QNetworkRequest.ContentTypeHeader, "text/plain;charset=utf-8")
            rep = self.net.get(rq) if cuerpo is None else self.net.post(rq, cuerpo)

            def fin():
                rep.deleteLater()
                a = rep.attribute(QNetworkRequest.RedirectionTargetAttribute)
                if a and saltos:          # Google guarda el informe y da la respuesta en otra dirección
                    a = url.resolved(a)
                    return pide(a, None, saltos - 1) if a.scheme() == url.scheme() else listo(False)
                listo(rep.error() == QNetworkReply.NoError and bytes(rep.readAll()).strip() == b"ok")
            rep.finished.connect(fin)
        pide(QUrl(core.BUZON_ERRORES), json.dumps(datos, ensure_ascii=False).encode())


class Aviso(QDialog):
    def __init__(self, informe, linea, detalle):
        super().__init__(informe.app)
        self.informe = informe
        self.datos = {"app": core.APP, "version": core.VERSION, "sistema": platform.platform()[:60], "error": linea, "detalle": detalle[:1000]}
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(core.APP)
        self.setFixedWidth(520)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        v.addWidget(label(tr('Algo ha fallado. ¿Se lo envías a Adam?'), "h2", True))
        v.addWidget(label(tr('Con tu informe puede encontrar el fallo y arreglarlo en la próxima versión, para ti y para los demás. Es un clic.'), None, True))
        self.nota = QLineEdit(placeholderText=tr('¿Qué estabas haciendo? (opcional)'), maxLength=300)
        self.nota.setAccessibleName(tr('¿Qué estabas haciendo? (opcional)'))
        v.addWidget(self.nota)
        self.ver = QPlainTextEdit("\n".join(x for x in (f"{core.APP} {core.VERSION}, {self.datos['sistema']}", linea, self.datos["detalle"]) if x), readOnly=True)
        self.ver.setAccessibleName(tr('Lo que se envía'))
        self.ver.setTabChangesFocus(True)
        self.ver.setFixedHeight(96)
        v.addWidget(label(tr('Se envía solo esto y lo que escribas arriba:'), "dim", True))
        v.addWidget(self.ver)
        v.addWidget(label(tr('No lleva tu nombre, tus enlaces ni tus archivos. Llega a un buzón privado de Adam en Google.'), "dim", True))
        self.nunca = QCheckBox(tr('No volver a preguntar'))
        self.no, self.si = button(tr('No enviar'), self.reject), button(tr('Enviar a Adam'), self.manda, True)
        for b in (self.no, self.si):
            b.setAutoDefault(False)
        v.addLayout(row(self.nunca, None, self.no, self.si))

    def showEvent(self, e):
        super().showEvent(e)
        self.setFixedHeight(self.layout().heightForWidth(self.width()))

    def manda(self):
        self.si.setEnabled(False)
        self.si.setText(tr('Enviando…'))
        vivo = [True]
        self.destroyed.connect(lambda *_: vivo.clear())
        self.informe.envia({**self.datos, "nota": limpia(self.nota.text().strip())}, lambda ok: vivo and self.enviado(ok))

    def enviado(self, ok):
        if ok:
            self.no.hide()
            self.si.setText(tr('Enviado. ¡Gracias!'))
            return QTimer.singleShot(1500, self, self.accept)
        self.si.setEnabled(True)
        self.si.setText(tr('Reintentar'))
        self.si.setToolTip(tr('No se ha podido enviar. Revisa la conexión a Internet.'))

    def done(self, r):
        if self.nunca.isChecked():
            self.informe.app.s.put("informes", False)
        super().done(r)


class Opinar(QDialog):
    """Opinión para Adam: de una a cinco estrellas y, si se quiere, un texto. Nunca se abre sola."""
    def __init__(self, informe, padre):
        super().__init__(padre)
        self.informe, self.nota = informe, 0
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(core.APP)
        self.setFixedWidth(480)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        v.addWidget(label(tr('¿Qué te parece Atrapa?'), "h2", True))
        self.estrellas = []
        for i in range(1, 6):
            b = button("☆", lambda i=i: self.pon(i))
            b.setAccessibleName(tr('Una estrella') if i == 1 else trf('{0} estrellas', i))
            b.setStyleSheet("font-size: 22px; padding: 4px 12px;")
            b.setAutoDefault(False)
            self.estrellas.append(b)
        v.addLayout(row(*self.estrellas, None))
        self.texto = QPlainTextEdit(placeholderText=tr('Qué te gusta, qué te falta o qué cambiarías (opcional)'))
        self.texto.setAccessibleName(tr('Qué te gusta, qué te falta o qué cambiarías (opcional)'))
        self.texto.setTabChangesFocus(True)
        self.texto.setFixedHeight(110)
        self.texto.textChanged.connect(self.mira)
        v.addWidget(self.texto)
        v.addWidget(label(tr('Adam recibe solo esto y la versión de Atrapa, en un buzón privado en Google. No escribas datos personales.'), "dim", True))
        self.no, self.si = button(tr('Cancelar'), self.reject), button(tr('Enviar a Adam'), self.manda, True)
        for b in (self.no, self.si):
            b.setAutoDefault(False)
        v.addLayout(row(None, self.no, self.si))
        self.mira()

    def showEvent(self, e):
        super().showEvent(e)
        self.setFixedHeight(self.layout().heightForWidth(self.width()))

    def pon(self, n):
        self.nota = n
        for i, b in enumerate(self.estrellas):
            b.setText("★" if i < n else "☆")
        self.mira()

    def mira(self):
        self.si.setEnabled(bool(self.nota or self.texto.toPlainText().strip()))

    def manda(self):
        self.si.setEnabled(False)
        self.si.setText(tr('Enviando…'))
        vivo = [True]
        self.destroyed.connect(lambda *_: vivo.clear())
        self.informe.envia({"tipo": "opinion", "app": core.APP, "version": core.VERSION, "nota": self.nota, "texto": self.texto.toPlainText().strip()[:600]},
                           lambda ok: vivo and self.enviado(ok))

    def enviado(self, ok):
        if ok:
            self.no.hide()
            self.si.setText(tr('Enviado. ¡Gracias!'))
            return QTimer.singleShot(1500, self, self.accept)
        self.si.setEnabled(True)
        self.si.setText(tr('Reintentar'))
        self.si.setToolTip(tr('No se ha podido enviar. Revisa la conexión a Internet.'))
