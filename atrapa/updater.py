"""Actualizaciones desde las versiones publicadas en GitHub.

Cada versión lleva dos archivos: uno pequeño con el código y el instalador completo.
El pequeño sirve mientras no cambien los componentes (Python, Qt, ffmpeg), que es lo que indica RUNTIME.
"""
import hashlib, re, shutil, zipfile
from .widgets import *

API = f"https://api.github.com/repos/{core.REPO}/releases/latest"
FILES = f"https://github.com/{core.REPO}/releases/download/"
SMALL, FULL = "Atrapa-actualizacion.zip", "Instalar-Atrapa.exe"
BOX = core.DATA / "actualizacion"
ALLOWED = re.compile(r"atrapa/[a-z_]+\.py|LEEME\.txt")


def number(v):
    m = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})", (v or "").strip())
    return tuple(int(x) for x in m[1].split(".")) if m else ()


def read_release(d):
    """Lo necesario de la respuesta de GitHub, o None si no hay nada más nuevo y utilizable."""
    if not isinstance(d, dict) or d.get("draft") or d.get("prerelease") or number(d.get("tag_name")) <= number(core.VERSION):
        return None
    files = {}
    for a in d.get("assets") or []:
        name, url, digest = a.get("name"), a.get("browser_download_url") or "", a.get("digest") or ""
        if name in (SMALL, FULL) and url.startswith(FILES) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            files[name] = dict(url=url, sha=digest[7:], size=a.get("size") or 0)
    return dict(version=d["tag_name"].strip().lstrip("v"), notes=(d.get("body") or "").strip()[:4000], files=files) if files else None


def install_small(path, root=core.ROOT):
    """Cambia el código por el nuevo. Devuelve False si este paquete pide componentes que no tenemos."""
    with zipfile.ZipFile(path) as z:
        info = json.loads(z.read("manifiesto.json"))
        if info["runtime"] != core.RUNTIME:
            return False
        names = info["files"]
        if "atrapa/ui.py" not in names or number(info["version"]) <= number(core.VERSION):
            raise ValueError("Paquete no válido")
        data = {}
        for n, sha in names.items():
            if not ALLOWED.fullmatch(n) or z.getinfo(n).file_size > 5_000_000:
                raise ValueError("Archivo no permitido")
            data[n] = z.read(n)
            if hashlib.sha256(data[n]).hexdigest() != sha:
                raise ValueError("Archivo dañado")
    new, cur, old = root / "atrapa.nueva", root / "atrapa", root / "atrapa.anterior"
    for d in (new, old):
        shutil.rmtree(d, ignore_errors=True)
    new.mkdir()
    for n, b in data.items():
        if n.startswith("atrapa/"):
            compile(b, n, "exec")             # un archivo a medias no llega a instalarse
            (new / n[7:]).write_bytes(b)
    cur.rename(old)                           # Atrapa.pyw la recupera si la nueva no arranca
    try:
        new.rename(cur)
    except OSError:
        old.rename(cur)
        raise
    if "LEEME.txt" in data:
        (root / "LEEME.txt").write_bytes(data["LEEME.txt"])
    if core.WIN:
        # Atrapa_is1: el instalador de la 2.7 en adelante (Inno Setup); Atrapa: el de antes.
        for key in ("Atrapa_is1", "Atrapa"):
            k = QSettings(r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + key, QSettings.NativeFormat)
            if k.contains("DisplayName"):
                k.setValue("DisplayVersion", info["version"])
                break
    return True


class Updater(QObject):
    found = Signal()
    said = Signal(str)

    def __init__(self, app):
        super().__init__(app)
        self.app, self.net, self.rep, self.new = app, QNetworkAccessManager(self), None, None
        self.timer = QTimer(self, interval=12 * 3600 * 1000, timeout=lambda: self.check(False))
        self.timer.start()
        QTimer.singleShot(8000, lambda: self.check(False))

    def ask(self, url, accept):
        rq = QNetworkRequest(QUrl(url))
        rq.setHeader(QNetworkRequest.UserAgentHeader, f"Atrapa/{core.VERSION}")
        rq.setRawHeader(b"Accept", accept)
        rq.setTransferTimeout(30000)
        return self.net.get(rq)

    def check(self, manual):
        if self.rep or not manual and not self.app.s["updates"]:
            return
        if manual:
            self.said.emit(tr('Buscando…'))
        self.rep = self.ask(API, b"application/vnd.github+json")
        self.rep.finished.connect(lambda: self.answer(manual))

    def answer(self, manual):
        rep, self.rep = self.rep, None
        rep.deleteLater()
        code = rep.attribute(QNetworkRequest.HttpStatusCodeAttribute)
        if rep.error() != QNetworkReply.NoError and code != 404:
            return self.said.emit(tr('No se pudo comprobar. Inténtalo más tarde.') if manual else "")
        try:
            new = read_release(json.loads(bytes(rep.readAll()))) if code != 404 else None
        except ValueError:
            new = None
        if not new or not manual and new["version"] == self.app.s["skip_version"]:
            return self.said.emit(tr('Tienes la última versión') if manual else "")
        fresh = not self.new or self.new["version"] != new["version"]
        self.new = new
        self.said.emit(trf('Hay una versión nueva: {0}', new['version']))
        self.found.emit()
        if manual:
            self.offer()
        elif fresh:
            self.app.toast(trf('Atrapa {0} disponible', new['version']), tr('Abre Atrapa y pulsa Actualizar, a la izquierda.'))

    def offer(self):
        UpdateDialog(self).exec()


class UpdateDialog(QDialog):
    def __init__(self, up):
        super().__init__(up.app)
        self.up, self.app, self.new, self.rep, self.out = up, up.app, up.new, None, None
        self.setWindowTitle(tr('Actualizar Atrapa'))
        self.setMinimumWidth(540)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        v.addWidget(label(trf('Atrapa {0} ya está aquí', self.new['version']), "h1"))
        v.addWidget(label(trf('Tienes la {0}. Tus descargas y ajustes se conservan.', core.VERSION), "dim", True))
        notes = QPlainTextEdit(re.sub(r"(?m)^#+\s*|\*\*", "", self.new["notes"]) or tr('Mejoras y correcciones.'), readOnly=True)
        notes.setFixedHeight(170)
        v.addWidget(notes)
        self.bar, self.msg = QProgressBar(maximum=1000, textVisible=False), label("", "dim", True)
        self.bar.hide()
        self.msg.hide()
        v.addWidget(self.bar)
        v.addWidget(self.msg)
        self.skip, self.later = button(tr('Saltar esta versión'), self.ignore), button(tr('Más tarde'), self.reject)
        self.go = button(tr('Actualizar'), self.start, True)
        v.addLayout(row(self.skip, None, self.later, self.go))

    def ignore(self):
        self.app.s.put("skip_version", self.new["version"])
        self.up.new = None
        self.up.found.emit()
        self.reject()

    def say(self, text, bad=False):
        self.msg.setObjectName("bad" if bad else "dim")
        self.msg.setStyleSheet("/**/")
        self.msg.setText(text)
        self.msg.show()

    def start(self):
        if self.app.pages["estudio"].c.p:
            return self.say(tr('Espera a que termine la conversión del Estudio.'), True)
        if self.app.m.engine:
            return self.say(tr('Se está actualizando el motor de descargas. Inténtalo en un minuto.'), True)
        self.fetch(SMALL if SMALL in self.new["files"] else FULL)

    def fetch(self, name):
        if name not in self.new["files"]:
            return self.fail(tr('A esta versión le falta el instalador. Inténtalo más tarde.'))
        self.name, self.file = name, self.new["files"][name]
        self.skip.setEnabled(False)
        self.go.setEnabled(False)
        self.later.setText(tr('Cancelar'))
        shutil.rmtree(BOX, ignore_errors=True)
        BOX.mkdir(parents=True, exist_ok=True)
        self.path, self.sha = BOX / name, hashlib.sha256()
        self.out = open(self.path, "wb")
        self.bar.setValue(0)
        self.bar.show()
        self.say(tr('Descargando la actualización…'))
        self.rep = self.up.ask(self.file["url"], b"application/octet-stream")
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
            self.say(trf('Descargando la actualización: {0} de {1}', fmt_size(got), fmt_size(size)))

    def done_(self):
        rep, self.rep = self.rep, None
        if rep.error() == QNetworkReply.NoError:
            self.rep = rep
            self.read()
            self.rep = None
        self.out.close()
        rep.deleteLater()
        if rep.error() != QNetworkReply.NoError:
            return self.fail(tr('No se pudo descargar. Revisa la conexión e inténtalo otra vez.'))
        if self.sha.hexdigest() != self.file["sha"]:
            return self.fail(tr('La descarga llegó dañada y no se ha instalado. Inténtalo otra vez.'))
        if self.name == FULL:
            self.accept()
            return self.app.leave_for(str(self.path), [])
        try:
            ok = install_small(self.path)
        except (OSError, ValueError, KeyError, TypeError, SyntaxError, zipfile.BadZipFile):
            return self.fail(tr('No se pudo instalar. No se ha cambiado nada.'))
        if not ok:
            return self.fetch(FULL)
        self.accept()
        self.app.leave_for(sys.executable, ["-s", str(core.ROOT / "Atrapa.pyw"), "--actualizado"])

    def fail(self, text):
        shutil.rmtree(BOX, ignore_errors=True)
        self.bar.hide()
        self.say(text, True)
        self.go.setText(tr('Reintentar'))
        self.go.setEnabled(True)
        self.skip.setEnabled(True)
        self.later.setText(tr('Más tarde'))

    def reject(self):
        if self.rep:
            rep, self.rep = self.rep, None
            rep.finished.disconnect(self.done_)
            rep.readyRead.disconnect(self.read)
            rep.abort()
            rep.deleteLater()
            self.out.close()
            shutil.rmtree(BOX, ignore_errors=True)
        super().reject()
