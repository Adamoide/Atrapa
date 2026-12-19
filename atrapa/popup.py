"""Aviso flotante que aparece abajo a la derecha al copiar el enlace de un vídeo."""
import re
from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtGui import QCursor
from .widgets import *

# Sitio -> forma que tiene la dirección de un vídeo, para no saltar con cualquier enlace.
SITES = {
    "youtube.com": ("YouTube", r"/(watch|shorts/|live/|playlist|@[^/]+|channel/|c/)"), "youtu.be": ("YouTube", r"/[\w-]+"),
    "music.youtube.com": ("YouTube Music", r"/(watch|playlist)"),
    "tiktok.com": ("TikTok", r"/(@[^/]+/(video|photo)/|t/|\w{6,})"), "instagram.com": ("Instagram", r"/([^/]+/)?(p|reels?|tv|stories)/"),
    "facebook.com": ("Facebook", r"/(watch|reel|share|[^/]+/videos)"), "fb.watch": ("Facebook", r"/\w+"),
    "twitter.com": ("X", r"/[^/]+/status/"), "x.com": ("X", r"/[^/]+/status/"), "vimeo.com": ("Vimeo", r"/(.+/)?\d+"),
    "dailymotion.com": ("Dailymotion", r"/(video|playlist)/"), "dai.ly": ("Dailymotion", r"/\w+"),
    "twitch.tv": ("Twitch", r"/(videos/|[^/]+/clip/)"), "clips.twitch.tv": ("Twitch", r"/\w+"),
    "soundcloud.com": ("SoundCloud", r"/[^/]+/[^/]+"), "bandcamp.com": ("Bandcamp", r"/(track|album)/"),
    "reddit.com": ("Reddit", r"/(r|user)/[^/]+/(comments|s)/"), "v.redd.it": ("Reddit", r"/\w+"), "bilibili.com": ("Bilibili", r"/video/"),
    "pinterest.com": ("Pinterest", r"/pin/"), "pin.it": ("Pinterest", r"/\w+"), "rtve.es": ("RTVE", r"/(play|alacarta)/.+"),
    "ted.com": ("TED", r"/talks/"), "archive.org": ("Internet Archive", r"/details/"),
}


def site_of(url):
    """Nombre del sitio si el enlace parece de un vídeo o audio; si no, None."""
    if not core.is_url(url):
        return None
    u = QUrl(url)
    host = re.sub(r"^(www|m|mobile|vm|vt|es|old)\.", "", u.host().lower())
    for s in sorted(SITES, key=len, reverse=True):
        if host == s or host.endswith("." + s):
            return SITES[s][0] if re.match(SITES[s][1], u.path()) else None
    return None


class Popup(QWidget):
    SECONDS, W = 15, 330

    def __init__(self, app):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.app, self.job, self.url, self.entry, self.kind = app, None, "", None, "video"
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)       # no te quita el foco de lo que estés haciendo
        self.setWindowTitle(tr('Enlace copiado'))
        self.setFixedWidth(self.W)
        f = QFrame(objectName="popup")
        out = QVBoxLayout(self)
        out.setContentsMargins(0, 0, 0, 0)
        out.addWidget(f)
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 10, 14, 14)
        v.setSpacing(9)
        self.more, self.x = self._icon(tr('Más opciones'), self.menu), self._icon(tr('Cerrar'), self.leave)
        head = label(tr('Enlace copiado'), "h3")
        v.addLayout(row(QLabel(pixmap=style.pix(style.LOGO, 22)), head, None, self.more, self.x))
        self.left = QProgressBar(maximum=1000, value=1000, textVisible=False)
        self.left.setStyleSheet("min-height: 3px; max-height: 3px;")
        v.addWidget(self.left)
        self.pic = QLabel(objectName="thumb")
        self.pic.setFixedSize(self.W - 30, 160)
        self.pic.setAlignment(Qt.AlignCenter)
        v.addWidget(self.pic)
        self.site, self.title, self.sub = label("", "tag"), label("", "h2", True), label("", "dim")
        self.title.setMaximumHeight(46)
        self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addLayout(row(self.site, None))
        v.addWidget(self.title)
        v.addWidget(self.sub)
        self.fmt = button("", self.formats, tip=tr('Cambiar formato, calidad o carpeta'))
        self.fmt.setStyleSheet("text-align: left;")
        v.addWidget(self.fmt)
        self.go = button("", self.download, True)
        self.later = self._icon(tr('Guardar para después'), self.keep)
        self.later.setObjectName("")
        self.later.setFixedSize(40, 36)
        self.go.setMinimumHeight(36)
        h = row(self.go, self.later)
        h.setStretch(0, 1)
        v.addLayout(h)
        self.clock = QTimer(self, interval=50, timeout=self.tick)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self, duration=170, easingCurve=QEasingCurve.OutCubic)
        app.thumbs.ready.connect(lambda u: self.entry and self.entry["thumb"] == u and self.picture())

    def _icon(self, tip, slot):
        b = QToolButton(objectName="flat", toolTip=tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda *_: slot())
        return b

    # ----- mostrar
    def offer(self, url, site):
        self.stop()
        self.url, self.entry, self.kind = url, None, "video"
        c = self.app.colors()
        for b, n in ((self.more, "mas"), (self.x, "cerrar"), (self.later, "reloj"), (self.fmt, "opciones")):
            b.setIcon(style.icon(n, c["dim"]))
        self.go.setIcon(style.icon("bajar", c["onaccent"]))
        self.site.setText(site)
        self.title.setText(tr('Leyendo el enlace…'))
        self.sub.setText(url.split("//", 1)[-1])
        self.pic.setPixmap(style.icon("video", c["dim"]).pixmap(44, 44))
        self.sync()
        self.ms = self.SECONDS * 1000
        self.left.show()
        self.place()
        if not self.isVisible():
            self.setWindowOpacity(0)
            self.show()
            self.fade.stop()
            self.fade.setStartValue(0.0)
            self.fade.setEndValue(1.0)
            self.fade.start()
        self.clock.start()
        self.job = core.look(self.app.s, core.normalize(url), self)
        self.job.done.connect(self.got)
        self.job.failed.connect(self.fail)

    def place(self):
        self.go.parentWidget().layout().activate()
        self.adjustSize()
        scr = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        r = scr.availableGeometry()
        self.move(r.right() - self.width() - 16, r.bottom() - self.height() - 16)

    def sync(self):
        """Textos de los botones según lo que se haya copiado."""
        home = self.app.pages["inicio"]
        self.fmt.setText("  " + home.opt.summary() + "  ·  " + home.folder.text().strip())
        have = self.entry and self.app.have(self.entry["url"], home.opt.mode.currentData())
        self.go.setText({"lista": tr(" Elegir vídeos"), "error": tr(" Abrir en Atrapa")}.get(self.kind, tr(" Descargar otra vez") if have else tr(" Descargar ahora")))
        self.later.setVisible(self.kind == "video")
        self.fmt.setVisible(self.kind != "error")

    def got(self, d):
        self.job = None
        if d.get("_type") == "playlist":
            es = [e for e in d.get("entries") or [] if e]
            if not es:
                return self.fail(tr('No he encontrado vídeos en este enlace.'))
            if len(es) == 1:
                self.entry = entry(es[0], d)
            else:
                self.kind, self.entry = "lista", dict(entry(es[0], d), title=d.get("title") or tr('Lista'))
                self.sub.setText(trf('Lista con {0} vídeos', len(es)))
        else:
            self.entry = entry(d)
        e = self.entry
        self.title.setText(QFontMetrics(self.title.font()).elidedText(e["title"], Qt.ElideRight, (self.W - 40) * 2 - 30))
        self.title.setToolTip(e["title"])
        if self.kind == "video":
            self.sub.setText("  ·  ".join(x for x in (e["channel"], tr('En directo') if d.get("is_live") else fmt_time(e["duration"]),
                                                     tr('Ya lo tienes') if self.app.have(e["url"], self.app.pages["inicio"].opt.mode.currentData()) else "") if x))
        self.picture()
        self.sync()
        self.place()

    def fail(self, e):
        self.job, self.kind = None, "error"
        self.title.setText(tr('No he podido leer este enlace'))
        self.sub.setText(e.split("\n")[0])
        self.sub.setToolTip(e)
        self.sync()
        self.place()

    def picture(self):
        p = self.app.thumbs.get(self.entry["thumb"])
        if p:
            self.pic.setPixmap(cover(p, self.pic.width(), self.pic.height(), self.devicePixelRatioF()))

    def tick(self):
        # La cuenta atrás se para con el ratón encima, con un menú abierto o mientras lee el enlace.
        if self.underMouse() or self.job or QApplication.activePopupWidget():
            return
        self.ms -= self.clock.interval()
        self.left.setValue(int(1000 * self.ms / (self.SECONDS * 1000)))
        if self.ms <= 0:
            self.leave()

    def stop(self):
        self.clock.stop()
        self.left.setValue(1000)
        if self.job:
            self.job.cancel()
            self.job = None

    def leave(self):
        self.stop()
        self.hide()

    # ----- acciones
    def data(self):
        return self.entry or dict(url=self.url, title=self.url)

    def download(self):
        if self.kind != "video":
            url = self.url
            self.leave()
            self.app.front()
            self.app.goto("inicio")
            return self.app.pages["inicio"].open_url(url, False)
        self.app.m.add([self.data()], self.app.pages["inicio"].options())
        self.leave()

    def keep(self):
        self.app.m.add([self.data()], self.app.pages["inicio"].options(), hold=True)
        self.leave()

    def formats(self):
        home, m = self.app.pages["inicio"], QMenu(self)
        for text, mode, f, q in ((tr('Vídeo MP4, máxima calidad'), "video", "mp4", "max"), (tr('Vídeo MP4, 1080p'), "video", "mp4", "1080"),
                                 (tr('Vídeo MP4, 720p'), "video", "mp4", "720"), (None,) * 4, (tr('Audio MP3, 320 kbps'), "audio", "mp3", "320"),
                                 (tr('Audio MP3, 192 kbps'), "audio", "mp3", "192"), (tr('Audio MP3, 128 kbps'), "audio", "mp3", "128"),
                                 (tr('Audio M4A, 256 kbps'), "audio", "m4a", "256")):
            if text is None:
                m.addSeparator()
                continue
            a = m.addAction(text, lambda a=(mode, f, q): (home.opt.choose(*a), self.sync()))
            a.setCheckable(True)
            a.setChecked(home.opt.current() == (mode, f, q))
        m.addSeparator()
        sub = m.addMenu(tr('Guardar en'))
        for f in ["", *self.app.s["recent_folders"]]:
            a = sub.addAction(f or Path(self.app.s["folder"]).name + tr(' (la de siempre)'), lambda f=f: (home.set_folder(f), self.sync()))
            a.setCheckable(True)
            a.setChecked(self.app.s["quick_folder"] == f)
        m.exec(self.fmt.mapToGlobal(self.fmt.rect().topLeft()) - QPoint(0, m.sizeHint().height()))

    def menu(self):
        m = QMenu(self)
        m.addAction(tr('Abrir Atrapa'), lambda: (self.leave(), self.app.front()))
        m.addSeparator()
        m.addAction(tr('No avisar durante 1 hora'), lambda: (self.leave(), self.app.mute(3600)))
        m.addAction(tr('No avisar más'), lambda: (self.leave(), self.app.pages["ajustes"].clip.setChecked(False)))
        m.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))
