"""El navegador integrado se descarga aparte: ocupa unos 240 MB y no todo el mundo lo usa.

Cada versión publicada lleva Atrapa-navegador.zip (lo crea herramientas/preparar.py): las piezas de Qt
que necesita el navegador, para la misma versión de Qt que trae el instalador.
"""
import hashlib, importlib.util, re, shutil, zipfile
import PySide6
from .widgets import *

NAME = "Atrapa-navegador.zip"
API = f"https://api.github.com/repos/{core.REPO}/releases/"
FILES = f"https://github.com/{core.REPO}/releases/download/"
BOX = core.DATA / "navegador-descarga"
SAFE = re.compile(r"PySide6/(?!.*\.\.)[A-Za-z0-9_.\-]+(/[A-Za-z0-9_.\-]+)*")
SITE = Path(PySide6.__file__).resolve().parent.parent      # la carpeta que contiene PySide6


def installed():
    return importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None


def asset(d):
    """El navegador de una versión publicada, o None."""
    if not isinstance(d, dict) or d.get("draft"):
        return None
    for a in d.get("assets") or []:
        url, digest = a.get("browser_download_url") or "", a.get("digest") or ""
        if a.get("name") == NAME and url.startswith(FILES) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            return dict(url=url, sha=digest[7:], size=a.get("size") or 0)
    return None


def unpack(path):
    """Coloca las piezas junto a PySide6. Si algo falla, quita lo que se haya copiado."""
    with zipfile.ZipFile(path) as z:
        info = json.loads(z.read("navegador.json"))
        if info.get("runtime") != core.RUNTIME or info.get("qt") != PySide6.__version__:
            raise ValueError("No es para esta versión")
        names = [n for n in z.namelist() if n != "navegador.json" and not n.endswith("/")]
        if not names or not all(SAFE.fullmatch(n) for n in names):
            raise ValueError("Archivo no permitido")
        done = []
        try:
            for n in names:
                dst = SITE / n
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(dst.name + ".parte")
                with z.open(n) as src, open(tmp, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                tmp.replace(dst)
                done.append(dst)
        except Exception:
            for p in done:
                p.unlink(missing_ok=True)
            raise


class Offer(QWidget):
    """Lo que se ve en la pestaña Navegador mientras no está descargado."""

    def __init__(self, page):
        super().__init__()
        self.page, self.net, self.rep, self.out, self.file = page, QNetworkAccessManager(self), None, None, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 40, 0, 0)
        v.setSpacing(12)
        v.addWidget(label(tr('El navegador se descarga aparte'), "h1"), 0, Qt.AlignHCenter)
        why = label(tr('Así Atrapa ocupa mucho menos. Son unos 100 MB, solo hace falta descargarlo una vez y luego funciona como siempre.'),
                    "dim", True)
        why.setAlignment(Qt.AlignHCenter)
        v.addWidget(why)
        self.bar, self.msg = QProgressBar(maximum=1000, textVisible=False), label("", "dim", True)
        self.bar.setFixedWidth(420)
        self.bar.hide()
        self.msg.hide()
        self.go = button(tr('Descargar el navegador'), self.start, True)
        v.addWidget(self.go, 0, Qt.AlignHCenter)
        v.addWidget(self.bar, 0, Qt.AlignHCenter)
        v.addWidget(self.msg, 0, Qt.AlignHCenter)
        v.addStretch(1)

    def ask(self, url, accept):
        rq = QNetworkRequest(QUrl(url))
        rq.setHeader(QNetworkRequest.UserAgentHeader, f"Atrapa/{core.VERSION}")
        rq.setRawHeader(b"Accept", accept)
        rq.setTransferTimeout(30000)
        return self.net.get(rq)

    def say(self, text, bad=False):
        self.msg.setObjectName("bad" if bad else "dim")
        self.msg.setStyleSheet("/**/")
        self.msg.setText(text)
        self.msg.show()

    def start(self):
        self.go.setEnabled(False)
        self.say(tr('Buscando…'))
        self.look(["tags/" + core.VERSION, "tags/v" + core.VERSION, "latest"])

    def look(self, where):
        """Primero el navegador de esta misma versión; si no está, el de la última publicada."""
        if not where:
            return self.fail(tr('No se pudo descargar. Revisa la conexión e inténtalo otra vez.'))
        rep = self.ask(API + where[0], b"application/vnd.github+json")
        rep.finished.connect(lambda: self.answer(rep, where[1:]))

    def answer(self, rep, rest):
        rep.deleteLater()
        try:
            self.file = asset(json.loads(bytes(rep.readAll()))) if rep.error() == QNetworkReply.NoError else None
        except ValueError:
            self.file = None
        if not self.file:
            return self.look(rest)
        shutil.rmtree(BOX, ignore_errors=True)
        BOX.mkdir(parents=True, exist_ok=True)
        self.path, self.sha = BOX / NAME, hashlib.sha256()
        self.out = open(self.path, "wb")
        self.bar.setValue(0)
        self.bar.show()
        self.say(tr('Descargando el navegador…'))
        self.rep = self.ask(self.file["url"], b"application/octet-stream")
        self.rep.readyRead.connect(self.read)
        self.rep.finished.connect(self.done_)

    def read(self):
        b = bytes(self.rep.readAll())
        self.sha.update(b)
        self.out.write(b)
        size = self.file["size"]
        if size:
            got = self.out.tell()
            self.bar.setValue(min(1000, int(1000 * got / size)))
            self.say(trf('Descargando el navegador: {0} de {1}', fmt_size(got), fmt_size(size)))

    def done_(self):
        rep = self.rep
        if rep.error() == QNetworkReply.NoError:
            self.read()
        self.rep = None
        self.out.close()
        rep.deleteLater()
        if rep.error() != QNetworkReply.NoError:
            return self.fail(tr('No se pudo descargar. Revisa la conexión e inténtalo otra vez.'))
        if self.sha.hexdigest() != self.file["sha"]:
            return self.fail(tr('La descarga llegó dañada y no se ha instalado. Inténtalo otra vez.'))
        self.say(tr('Instalando el navegador…'))
        self.bar.setMaximum(0)
        QTimer.singleShot(50, self.install)

    def install(self):
        try:
            unpack(self.path)
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
            return self.fail(tr('No se pudo instalar el navegador. Inténtalo otra vez.'))
        finally:
            shutil.rmtree(BOX, ignore_errors=True)
        importlib.invalidate_caches()
        self.page.ready()

    def fail(self, text):
        if self.out and not self.out.closed:
            self.out.close()
        shutil.rmtree(BOX, ignore_errors=True)
        self.bar.setMaximum(1000)
        self.bar.hide()
        self.say(text, True)
        self.go.setText(tr('Reintentar'))
        self.go.setEnabled(True)

    def cancel(self):
        if self.rep:
            rep, self.rep = self.rep, None
            rep.finished.disconnect(self.done_)
            rep.readyRead.disconnect(self.read)
            rep.abort()
            rep.deleteLater()
            self.out.close()
            shutil.rmtree(BOX, ignore_errors=True)
