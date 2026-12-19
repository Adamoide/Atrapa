"""Piezas compartidas por todas las páginas."""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
from PySide6.QtCore import QAbstractListModel, QDateTime, QEvent, QFile, QModelIndex, QObject, QPoint, QProcess, QRect, QRectF, QSettings, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import *
from . import core, style
from .core import fmt_size, fmt_time
from .idioma import tr, trf, LANG

BITRATES = [(tr('320 kbps'), "320"), (tr('256 kbps'), "256"), (tr('192 kbps'), "192"), (tr('128 kbps'), "128")]
QUALITIES = [(tr('Máxima disponible'), "max"), ("4K (2160p)", "2160"), ("2K (1440p)", "1440"), (tr('Full HD (1080p)'), "1080"),
             (tr('HD (720p)'), "720"), ("480p", "480"), ("360p", "360")]
STATUS = {"espera": tr('En cola'), "programada": tr('Programada'), "activa": tr('Descargando'), "pausada": tr('En pausa'),
          "lista": tr('Completada'), "error": tr('Con error')}


# ---------- piezas ----------
def label(text="", name=None, wrap=False):
    l = QLabel(text)
    l.setTextFormat(Qt.PlainText)      # los títulos vienen de Internet: nunca como HTML
    l.setWordWrap(wrap)
    if name:
        l.setObjectName(name)
    return l


def button(text, slot, main=False, tip=None):
    b = QPushButton(text)
    b.clicked.connect(lambda *_: slot())
    b.setCursor(Qt.PointingHandCursor)
    if main:
        b.setObjectName("main")
    if tip:
        b.setToolTip(tip)
    return b


def combo(options, value=None):
    c = QComboBox()
    for text, data in options:
        c.addItem(text, data)
    if value is not None:
        c.setCurrentIndex(max(0, c.findData(value)))
    return c


def row(*items, margins=(0, 0, 0, 0)):
    h = QHBoxLayout()
    h.setContentsMargins(*margins)
    h.setSpacing(8)
    for i in items:
        if i is None:
            h.addStretch()
        elif isinstance(i, QLayout):
            h.addLayout(i)
        else:
            h.addWidget(i)
    return h


def card():
    f = QFrame(objectName="card")
    v = QVBoxLayout(f)
    v.setContentsMargins(16, 14, 16, 14)
    v.setSpacing(10)
    return f, v


def tree(headers, widths):
    t = QTreeWidget()
    t.setHeaderLabels(headers)
    t.setRootIsDecorated(False)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.header().setStretchLastSection(False)
    t.header().setSectionResizeMode(0, QHeaderView.Stretch)
    for i, w in enumerate(widths, 1):
        t.setColumnWidth(i, w)
    return t


def reveal(path):
    p = Path(path)
    if core.WIN and p.exists():
        subprocess.Popen(f'explorer /select,"{p}"')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent)))


class Thumbs(QObject):
    """Miniaturas con copia en disco, para verlas también sin conexión."""
    ready = Signal(str)

    def __init__(self):
        super().__init__()
        self.net, self.mem, self.asked = QNetworkAccessManager(self), {}, set()
        self.dir = core.DATA / "miniaturas"
        self.dir.mkdir(exist_ok=True)

    def get(self, url):
        if url in self.mem:
            return self.mem[url]
        if not url or url in self.asked or not url.startswith(("http://", "https://")):
            return None
        self.asked.add(url)
        f = self.dir / (hashlib.sha1(url.encode()).hexdigest() + ".jpg")
        p = QPixmap()
        if f.exists() and p.load(str(f)):
            self._keep(url, p)
            return p
        rq = QNetworkRequest(QUrl(url))
        rq.setTransferTimeout(15000)
        rep = self.net.get(rq)

        def end():
            p = QPixmap()
            if rep.error() == QNetworkReply.NoError and p.loadFromData(rep.readAll()):
                p = p.scaled(480, 480, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                p.save(str(f), "JPG", 88)
                self._keep(url, p)
                self.ready.emit(url)
            rep.deleteLater()
        rep.finished.connect(end)
        return None

    def _keep(self, url, p):
        if len(self.mem) > 250:
            old = next(iter(self.mem))
            del self.mem[old]
            self.asked.discard(old)
        self.mem[url] = p


def cover(p, w, h, dpr=1.0):
    """Recorta la imagen para llenar el hueco sin deformarla."""
    s = p.scaled(int(w * dpr), int(h * dpr), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    s = s.copy((s.width() - int(w * dpr)) // 2, (s.height() - int(h * dpr)) // 2, int(w * dpr), int(h * dpr))
    s.setDevicePixelRatio(dpr)
    return s


class Switch(QAbstractButton):
    def __init__(self, app, on):
        super().__init__(checkable=True, checked=on)
        self.app = app
        self.setFixedSize(42, 24)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _e):
        c = self.app.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(c["accent"]), 1.5) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(c["accent"] if self.isChecked() else c["line"]))
        p.drawRoundedRect(QRectF(1, 1, 40, 22), 11, 11)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["onaccent"] if self.isChecked() else c["dim"]))
        p.drawEllipse(QRectF(21 if self.isChecked() else 4, 4, 16, 16))


class Page(QWidget):
    def __init__(self, app, title, sub):
        super().__init__()
        self.app, self.s, self.store, self.m = app, app.s, app.store, app.m
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(28, 22, 28, 22)
        self.v.setSpacing(14)
        if title:
            self.v.addWidget(label(title, "h1"))
            self.v.addWidget(label(sub, "dim", True))

    def shown(self):
        pass


class Options(QWidget):
    """Tipo, formato y calidad. Lo usan Inicio y Siguiendo."""
    def __init__(self, s):
        super().__init__()
        self.s = s
        self.mode = combo([(tr('Vídeo'), "video"), (tr('Audio'), "audio")], s["last_mode"])
        self.quality = combo(QUALITIES, s["last_quality"])
        self.rate = combo(BITRATES, s["last_rate"])
        self.format = QComboBox()
        self.subs = QCheckBox(tr('Subtítulos'))
        self.subs.setChecked(s["subs"])
        self.setLayout(row(self.mode, self.format, self.quality, self.rate))
        self.mode.currentIndexChanged.connect(self.sync)
        self.format.currentIndexChanged.connect(self.sync_rate)
        self.sync()

    def sync(self, *_):
        video = self.mode.currentData() == "video"
        self.format.blockSignals(True)
        self.format.clear()
        for f in (("mp4", "mkv", "webm") if video else ("mp3", "m4a", "opus", "flac", "wav")):
            self.format.addItem(f.upper(), f)
        self.format.setCurrentIndex(max(0, self.format.findData(self.s["container" if video else "audio_format"])))
        self.format.blockSignals(False)
        self.quality.setVisible(video)
        self.subs.setEnabled(video)
        self.sync_rate()

    def sync_rate(self, *_):      # FLAC y WAV no tienen kbps que elegir
        self.rate.setVisible(self.mode.currentData() == "audio" and self.format.currentData() in ("mp3", "m4a", "opus"))

    def current(self):
        video = self.mode.currentData() == "video"
        return self.mode.currentData(), self.format.currentData(), self.quality.currentData() if video else self.rate.currentData()

    def choose(self, mode, fmt, q):
        self.mode.setCurrentIndex(self.mode.findData(mode))
        self.format.setCurrentIndex(self.format.findData(fmt))
        w = self.quality if mode == "video" else self.rate
        w.setCurrentIndex(w.findData(q))

    def summary(self):
        mode, fmt, q = self.current()
        if mode == "video":
            return f"{fmt.upper()} {tr('máxima') if q == 'max' else q + 'p'}"
        return fmt.upper() + (f" {q} kbps" if fmt in ("mp3", "m4a", "opus") else "")

    def value(self):
        video = self.mode.currentData() == "video"
        o = dict(mode=self.mode.currentData(), quality=self.quality.currentData(), format=self.format.currentData(),
                 rate=self.rate.currentData(), subs=video and self.subs.isChecked())
        self.s.put("last_mode", o["mode"])
        self.s.put("container" if video else "audio_format", o["format"])
        self.s.put("last_quality" if video else "last_rate", o["quality"] if video else o["rate"])
        return o


def entry(e, parent=None):
    """Pasa un resultado de yt-dlp a lo que guarda la cola."""
    url = e.get("webpage_url") or e.get("original_url") or e.get("url") or ""
    th = e.get("thumbnail") or next((t["url"] for t in reversed(e.get("thumbnails") or []) if t.get("url")), "")
    return dict(id=str(e.get("id") or url), url=url, title=e.get("title") or url, duration=e.get("duration") or 0, thumb=th,
                channel=e.get("channel") or e.get("uploader") or (parent or {}).get("channel") or "", views=e.get("view_count"))
