"""Ventana y páginas de Atrapa."""
from PySide6.QtNetwork import QNetworkInformation
from .widgets import *
from .home import Home
from .popup import Popup, site_of
from .browser import Browser
from .settings import Goodbye, SettingsPage
from .updater import Updater
from .informe import Informe
from .recuento import Recuento, preguntar


SIDE_WIDE, SIDE_NARROW = 212, 68     # ancho de la barra lateral, normal y solo iconos
COMPACT_BELOW = 1180                 # por debajo de este ancho de ventana se compacta
COMPACT_MIN = 960                    # ancho mínimo de la ventana (ya con la barra compacta)


class Player(QDialog):
    def __init__(self, files, parent):
        super().__init__(parent)
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(960, 620)
        self.files, self.n, self.a, self.b = files, 0, None, None
        self.p, self.out, self.vid = QMediaPlayer(self), QAudioOutput(self), QVideoWidget()
        self.p.setAudioOutput(self.out)
        self.p.setVideoOutput(self.vid)
        self.slider, self.t = QSlider(Qt.Horizontal), label("0:00", "dim")
        self.slider.sliderMoved.connect(self.p.setPosition)
        self.play = button(tr('Pausa'), self.toggle, True)
        self.ab = button(tr('Bucle A-B'), self.loop, tip=tr('Primer clic: principio. Segundo: final. Tercero: quitar.'))
        self.speed = combo([(f"{x}×".replace(".", ","), x) for x in (.5, .75, 1.0, 1.25, 1.5, 2.0)], 1.0)
        self.speed.currentIndexChanged.connect(lambda *_: self.p.setPlaybackRate(self.speed.currentData()))
        vol = QSlider(Qt.Horizontal, maximum=100, value=80)
        vol.setFixedWidth(110)
        vol.valueChanged.connect(lambda x: self.out.setVolume(x / 100))
        self.out.setVolume(.8)
        self.bg, self.held = parent.s["bg_audio"], False
        self.err = label("", "bad", True)
        v = QVBoxLayout(self)
        v.addWidget(self.vid, 1)
        v.addWidget(self.err)
        v.addLayout(row(self.slider, self.t))
        prev, nxt = button(tr('Anterior'), lambda: self.go(-1)), button(tr('Siguiente'), lambda: self.go(1))
        v.addLayout(row(self.play, prev, nxt, self.ab, self.speed, None, button(tr('Pantalla completa'), self.full), label(tr('Volumen')), vol))
        for b in (prev, nxt):
            b.setVisible(len(files) > 1)
        self.p.positionChanged.connect(self.tick)
        self.p.durationChanged.connect(self.slider.setMaximum)
        self.p.playbackStateChanged.connect(lambda s: self.play.setText(tr('Pausa') if s == QMediaPlayer.PlayingState else tr('Reproducir')))
        self.p.mediaStatusChanged.connect(lambda s: s == QMediaPlayer.EndOfMedia and self.n + 1 < len(self.files) and self.go(1))
        self.p.errorOccurred.connect(lambda *_: self.err.setText(tr('No puedo reproducir este archivo aquí. Ábrelo con tu programa habitual.')))
        for key, f in ((Qt.Key_Space, self.toggle), (Qt.Key_Left, lambda: self.p.setPosition(max(0, self.p.position() - 5000))),
                       (Qt.Key_Right, lambda: self.p.setPosition(self.p.position() + 5000)), (Qt.Key_F, self.full)):
            QShortcut(QKeySequence(key), self, f)
        self.go(0)

    def go(self, d):
        self.n = (self.n + d) % len(self.files)
        self.a = self.b = None
        self.ab.setText(tr('Bucle A-B'))
        self.err.clear()
        self.setWindowTitle(Path(self.files[self.n]).stem)
        self.p.setSource(QUrl.fromLocalFile(self.files[self.n]))
        self.p.play()

    def toggle(self):
        self.p.pause() if self.p.isPlaying() else self.p.play()

    def full(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def loop(self):
        x = self.p.position()
        if self.a is None:
            self.a = x
            self.ab.setText(tr('Marcar final'))
        elif self.b is None and x > self.a:
            self.b = x
            self.ab.setText(tr('Quitar bucle'))
        else:
            self.a = self.b = None
            self.ab.setText(tr('Bucle A-B'))

    def tick(self, x):
        if self.b is not None and x >= self.b:
            self.p.setPosition(self.a)
        if not self.slider.isSliderDown():
            self.slider.setValue(x)
        self.t.setText(f"{fmt_time(x / 1000) or '0:00'} / {fmt_time(self.p.duration() / 1000) or '0:00'}")

    def changeEvent(self, e):
        # Con "audio en segundo plano" apagado, se para al irte a otra ventana y sigue al volver.
        if e.type() == QEvent.ActivationChange and not self.bg:
            if not self.isActiveWindow() and self.p.isPlaying():
                self.held = True
                self.p.pause()
            elif self.isActiveWindow() and self.held:
                self.held = False
                self.p.play()
        super().changeEvent(e)

    def closeEvent(self, e):
        self.p.stop()
        super().closeEvent(e)


# ---------- Estudio ----------
class Studio(Page):
    def __init__(self, app):
        super().__init__(app, tr('Estudio'), tr('Convierte, recorta, comprime o extrae el audio. Arrastra archivos aquí; los originales no se tocan.'))
        self.c = core.Converter()
        self.files, self.reserved = [], set()
        self.setAcceptDrops(True)
        self.v.addLayout(row(button(tr('Añadir archivos'), self.pick), button(tr('Vaciar lista'), self.clear), None))
        self.tree = tree([tr('Archivo'), tr('Estado')], [330])
        self.tree.itemDoubleClicked.connect(self.open)
        self.v.addWidget(self.tree, 1)
        f, v = card()
        self.preset = combo([(tr(k), k) for k in core.PRESETS])
        self.height = combo([(tr('Resolución original'), 0), ("1080p", 1080), ("720p", 720), ("480p", 480), ("360p", 360)])
        self.quality = combo([(tr('Calidad alta'), 18), (tr('Calidad normal'), 23), (tr('Archivo pequeño'), 28), (tr('Muy pequeño'), 33)], 23)
        self.rotate = combo([(tr('Sin girar'), 0), (tr('Girar 90° a la derecha'), 90), (tr('Girar 180°'), 180), (tr('Girar 90° a la izquierda'), 270)])
        self.speed = combo([(tr('Velocidad normal'), 1.0), ("0,5×", .5), ("0,75×", .75), ("1,25×", 1.25), ("1,5×", 1.5), ("2×", 2.0)], 1.0)
        self.start, self.end = QLineEdit(placeholderText=tr('Desde 0:00')), QLineEdit(placeholderText=tr('Hasta el final'))
        for w in (self.start, self.end):
            w.setFixedWidth(120)
        self.vol = QSpinBox(minimum=10, maximum=400, value=100, suffix=" %", singleStep=10)
        self.norm, self.mute = QCheckBox(tr('Igualar volumen')), QCheckBox(tr('Quitar sonido'))
        v.addLayout(row(self.preset, self.height, self.quality, self.rotate, None))
        v.addLayout(row(label(tr('Recortar')), self.start, self.end, self.speed, None))
        v.addLayout(row(label(tr('Volumen')), self.vol, self.norm, self.mute, None))
        self.msg = label("", "bad", True)
        v.addLayout(row(self.msg, None, button(tr('Cancelar'), self.c.stop), button(tr('Convertir'), self.convert, True)))
        self.v.addWidget(f)
        self.preset.currentIndexChanged.connect(self.sync)
        self.sync()
        self.c.progress.connect(lambda r, p: self.status(r, trf('Convirtiendo, {0:.0f} %', p)))
        self.c.done.connect(self.done)

    def sync(self):
        k = core.PRESETS[self.preset.currentData()][1]
        for w, kinds in ((self.height, "vg"), (self.quality, "v"), (self.rotate, "vg"), (self.speed, "vga"), (self.vol, "va"),
                         (self.norm, "va"), (self.mute, "v")):
            w.setEnabled(k in kinds)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def pick(self):
        exts = " ".join("*." + x for x in sorted(core.VIDEO_EXT | core.AUDIO_EXT | {"gif"}))
        self.add(QFileDialog.getOpenFileNames(self, tr('Elige archivos'), self.s["folder"], trf('Vídeo y audio ({0});;Todos (*)', exts))[0])

    def add(self, files):
        for f in files:
            if Path(f).is_file():
                self.files.append(dict(src=f, out="", busy=False))
                r = QTreeWidgetItem([Path(f).name, tr('Listo para convertir')])
                r.setToolTip(0, f)
                self.tree.addTopLevelItem(r)

    def clear(self):
        if any(f["busy"] for f in self.files):
            return self.msg.setText(tr('Espera a que termine o cancela antes de vaciar.'))
        self.files.clear()
        self.tree.clear()
        self.msg.clear()

    def status(self, r, t):
        self.tree.topLevelItem(r).setText(1, t)
        self.tree.topLevelItem(r).setToolTip(1, t)

    def convert(self):
        self.msg.clear()
        try:
            a, b = core.parse_time(self.start.text()), core.parse_time(self.end.text())
            if b is not None and b <= (a or 0):
                raise ValueError(tr('El final del recorte debe ir después del principio.'))
        except ValueError as e:
            return self.msg.setText(str(e))
        chosen = {self.tree.indexOfTopLevelItem(i) for i in self.tree.selectedItems()} or range(len(self.files))
        if not self.files:
            return self.msg.setText(tr('Añade primero algún archivo.'))
        name, sp = self.preset.currentData(), self.speed.currentData()
        kind = core.PRESETS[name][1]
        sp = 1.0 if kind == "c" else sp
        for r in sorted(chosen):
            f = self.files[r]
            if f["busy"]:
                continue
            base = Path(self.s["folder"]) / tr('Estudio') / f"{Path(f['src']).stem}.{core.PRESETS[name][0]}"
            dst, n = core.unique(base), 2
            while str(dst) in self.reserved:
                dst = core.unique(base.with_name(f"{base.stem} ({n}){base.suffix}"))
                n += 1
            self.reserved.add(str(dst))
            args = core.convert_args(f["src"], dst, name, a, b, self.height.currentData(), self.quality.currentData(), self.vol.value(),
                                     self.norm.isChecked(), self.mute.isChecked(), self.rotate.currentData(), sp)
            f["busy"] = True
            self.status(r, tr('En cola'))
            self.c.add(r, args, dst, b - (a or 0) if b is not None else None, sp)

    def done(self, r, out, err):
        self.files[r].update(busy=False, out=out)
        self.status(r, err or trf('Hecho, {0}. Doble clic: ver archivo', fmt_size(Path(out).stat().st_size)))

    def open(self, it, _c):
        f = self.files[self.tree.indexOfTopLevelItem(it)]
        reveal(f["out"] or f["src"])


# ---------- Siguiendo ----------
class Following(Page):
    def __init__(self, app):
        super().__init__(app, tr('Siguiendo'), tr('Añade canales o listas y Atrapa te avisará cuando publiquen algo nuevo.'))
        self.jobs = {}
        self.url = QLineEdit(placeholderText=tr('Enlace del canal o de la lista'))
        self.url.returnPressed.connect(self.add)
        self.v.addLayout(row(self.url, button(tr('Seguir'), self.add, True), button(tr('Comprobar ahora'), lambda: self.check(True))))
        self.msg = label("", "dim", True)
        self.v.addWidget(self.msg)
        split = QSplitter()
        self.ch = tree([tr('Canal'), tr('Nuevos')], [70])
        self.ch.setMaximumWidth(300)
        self.ch.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ch.itemSelectionChanged.connect(self.videos)
        self.vids = tree([tr('Vídeo'), tr('Duración'), tr('Estado')], [80, 80])
        split.addWidget(self.ch)
        split.addWidget(self.vids)
        split.setStretchFactor(1, 1)
        self.v.addWidget(split, 1)
        self.opt = Options(self.s)
        self.v.addLayout(row(self.opt, self.opt.subs, None, button(tr('Dejar de seguir'), self.remove), button(tr('Descargar selección'), self.download, True)))
        self.timer = QTimer(self, interval=10 * 60 * 1000, timeout=lambda: self.check(False))
        self.timer.start()
        QTimer.singleShot(15000, lambda: self.check(False))
        self.load()

    def load(self):
        cur = self.current()
        self.ch.blockSignals(True)
        self.ch.clear()
        for f in self.store.q("select f.*, (select count(*) from seen s where s.follow=f.id and isnew=1) n from follows f order by name collate nocase"):
            r = QTreeWidgetItem([f["name"], str(f["n"] or "")])
            r.setData(0, Qt.UserRole, f["id"])
            r.setToolTip(0, f["url"])
            self.ch.addTopLevelItem(r)
            if f["id"] == cur:
                r.setSelected(True)
        self.ch.blockSignals(False)
        if not self.ch.selectedItems() and self.ch.topLevelItemCount():
            self.ch.topLevelItem(0).setSelected(True)
        self.videos()
        self.app.badge()

    def current(self):
        s = self.ch.selectedItems()
        return s[0].data(0, Qt.UserRole) if s else None

    def videos(self):
        self.vids.clear()
        for s in self.store.q("select * from seen where follow=? order by isnew desc, rowid desc", self.current()):
            r = QTreeWidgetItem([s["title"], fmt_time(s["duration"]), tr('Nuevo') if s["isnew"] else ""])
            r.setData(0, Qt.UserRole, s)
            self.vids.addTopLevelItem(r)

    def add(self):
        u = self.url.text().strip()
        if not core.is_url(u):
            return self.msg.setText(tr("Pega el enlace completo, empezando por https://"))
        u = core.normalize(core.list_url(u) or u)
        if self.store.q("select 1 from follows where url=?", u):
            return self.msg.setText(tr('Ya sigues este canal.'))
        self.msg.setText(tr('Consultando el canal…'))
        self.fetch(None, u)

    def fetch(self, fid, url):
        j = core.JsonJob(core.probe_args(self.s, url, 20), self, core.probe_timeout(url))
        self.jobs[url] = j
        j.done.connect(lambda d: self.got(fid, url, d))
        j.failed.connect(lambda e: self.fail(fid, url, e))

    def fail(self, fid, url, e):
        self.jobs.pop(url, None)
        self.msg.setText(e)
        if fid:
            self.store.run("update follows set checked=? where id=?", time.time(), fid)

    def got(self, fid, url, d):
        self.jobs.pop(url, None)
        if d.get("_type") != "playlist":
            return self.msg.setText(tr('Ese enlace es de un vídeo suelto, no de un canal ni de una lista.'))
        first = fid is None
        if first:
            fid = self.store.run("insert into follows(url,name,checked) values(?,?,?)", url, d.get("channel") or d.get("title") or url, time.time())
            self.url.clear()
        elif not self.store.q("select 1 from follows where id=?", fid):
            return
        fresh = 0
        for e in reversed([entry(x, d) for x in d.get("entries") or [] if x]):
            if not self.store.q("select 1 from seen where follow=? and vid=?", fid, e["id"]):
                self.store.run("insert into seen values(?,?,?,?,?,?,?)", fid, e["id"], e["url"], e["title"], e["thumb"], e["duration"], 0 if first else 1)
                fresh += not first
        self.store.run("update follows set checked=? where id=?", time.time(), fid)
        self.msg.setText("" if self.jobs else trf('Comprobado a las {0}', time.strftime('%H:%M')))
        if fresh:
            self.app.toast(tr('Vídeos nuevos'), f"{d.get('channel') or d.get('title')}: {fresh}")
        self.load()

    def check(self, force):
        old = time.time() - self.s["follow_hours"] * 3600
        for f in self.store.q("select * from follows"):
            if f["url"] not in self.jobs and (force or f["checked"] < old):
                self.fetch(f["id"], f["url"])
        if self.jobs:
            self.msg.setText(tr('Comprobando canales…'))

    def remove(self):
        fid = self.current()
        if fid and self.app.ask(tr('¿Dejar de seguir este canal? Lo descargado se conserva.')):
            self.store.run("delete from follows where id=?", fid)
            self.store.run("delete from seen where follow=?", fid)
            self.load()

    def download(self):
        sel = [r.data(0, Qt.UserRole) for r in self.vids.selectedItems()]
        if not sel:
            return self.msg.setText(tr('Selecciona uno o varios vídeos de la derecha.'))
        name = self.ch.selectedItems()[0].text(0)
        if self.app.enqueue([dict(s, channel=name) for s in sel], self.opt.value()):
            for s in sel:
                self.store.run("update seen set isnew=0 where follow=? and vid=?", s["follow"], s["vid"])
            self.load()
            self.app.goto("inicio")


# ---------- Ventana ----------
class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.s, self.store = core.Settings(), core.Store()
        self.m, self.thumbs = core.Manager(self.store, self.s), Thumbs()
        self.quitting, self.after, self.last_clip, self.clips = False, None, ("", 0), []
        self.going_on = False
        self.own_copy, self.quiet_until = "", 0
        self.setWindowTitle(core.APP)
        self.setWindowIcon(style.logo())
        self.resize(1300, 840)
        self.setMinimumSize(COMPACT_MIN, 640)
        self.compact = False
        self.side = side = QWidget(objectName="side")
        side.setFixedWidth(SIDE_WIDE)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 18, 12, 16)
        sv.setSpacing(4)
        mark = QLabel(pixmap=style.pix(style.LOGO, 34))
        self.brand = label(core.APP, "brand")
        sv.addLayout(row(mark, self.brand, None, margins=(4, 0, 0, 16)))
        self.stack, self.pages, self.nav = QStackedWidget(), {}, {}
        for key, name, cls in (("inicio", tr('Inicio'), Home), ("estudio", tr('Estudio'), Studio), ("siguiendo", tr('Siguiendo'), Following), ("navegador", tr('Navegador'), Browser),
                               ("ajustes", tr('Ajustes'), SettingsPage)):
            b = QPushButton()
            self.side_text(b, "  " + name)
            b.setIconSize(QSize(19, 19))
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setFocusPolicy(Qt.TabFocus)
            b.clicked.connect(lambda _=0, k=key: self.goto(k))
            if key == "ajustes":
                sv.addStretch()
                self.update_btn = button("", lambda: self.updater.offer())
                self.update_btn.setObjectName("update")
                self.update_btn.hide()
                sv.addWidget(self.update_btn)
            sv.addWidget(b)
            if key == "ajustes":
                self.theme_btn = button("", self.swap_theme)
                self.theme_btn.setIconSize(QSize(19, 19))
                self.theme_btn.setFocusPolicy(Qt.TabFocus)
                sv.addWidget(self.theme_btn)
            self.nav[key] = (b, name)
            self.pages[key] = cls(self)
            self.stack.addWidget(self.pages[key])
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.stack, 1)
        root = QWidget()
        h = row(side, right)
        h.setSpacing(0)
        h.setStretch(1, 1)
        root.setLayout(h)
        self.setCentralWidget(root)
        self.setAcceptDrops(True)

        self.tray = QSystemTrayIcon(style.logo(), self)
        menu = QMenu(self)
        menu.addAction(tr('Abrir Atrapa'), self.front)
        menu.addAction(tr('Pausar todo'), self.m.pause_all)
        menu.addAction(tr('Reanudar todo'), self.m.resume_all)
        menu.addSeparator()
        menu.addAction(tr('Salir'), self.quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(core.APP)
        self.tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and self.front())
        self.tray.show()
        self.m.finished.connect(self.on_finished)
        QGuiApplication.clipboard().dataChanged.connect(self.on_clip)
        QShortcut(QKeySequence("Ctrl+Shift+V"), self, self.paste_go)
        self.popup = Popup(self)
        self.watch_network()
        self.updater = Updater(self)
        self.updater.said.connect(lambda t: self.pages["ajustes"].news.say(t))
        self.updater.found.connect(self.show_update)
        self.recuento = Recuento(self)
        self.informe = Informe(self)
        core.al_fallar[0] = self.informe.tecnico
        # La página de ajustes se rehace al importar ajustes: se busca la que esté viva en cada aviso.
        self.m.engine_busy.connect(lambda on: self.pages["ajustes"].engine_busy(on))
        self.m.engine_done.connect(lambda ok, manual: self.pages["ajustes"].engine_done(ok, manual))
        self.apply_theme()
        self.goto("inicio")
        self.badge()
        self.pages["inicio"].edit.setFocus()
        QTimer.singleShot(0, self.m.pump)

    def rebuild_settings(self):
        """Tras importar o restablecer, se rehace la página con los valores nuevos."""
        old = self.pages["ajustes"]
        new = self.pages["ajustes"] = SettingsPage(self)
        self.stack.insertWidget(self.stack.indexOf(old), new)
        self.stack.removeWidget(old)
        old.deleteLater()
        self.pages["inicio"].refresh()
        self.apply_theme()
        self.goto("ajustes")

    def colors(self):
        return style.colors(self.s["tema"], self.s["accent"])

    def swap_theme(self):
        self.s.put("tema", "claro" if self.s["tema"] == "oscuro" else "oscuro")
        self.apply_theme()

    def apply_theme(self):
        c, dark = self.colors(), self.s["tema"] == "oscuro"
        QApplication.instance().setStyleSheet(style.qss(self.s["tema"], self.s["accent"], core.DATA / "ui"))
        for key, (b, _n) in self.nav.items():
            b.setIcon(style.icon(key, c["dim"], c["accent"]))
        self.theme_btn.setIcon(style.icon("sol" if dark else "luna", c["dim"]))
        self.side_text(self.theme_btn, "  " + (tr("Claro") if dark else tr("Oscuro")))
        if self.compact:
            self.update_btn.setIcon(style.icon("girar", c["onaccent"]))
        self.pages["inicio"].restyle()
        self.pages["navegador"].restyle()
        if "ajustes" in self.pages:
            self.pages["ajustes"].sync_theme()
        if core.WIN:                       # la barra de título sigue al tema (Windows 11)
            import ctypes
            try:
                for attr, val in ((20, int(dark)), (35, int(c["side"][5:7] + c["side"][3:5] + c["side"][1:3], 16))):
                    v = ctypes.c_int(val)
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(self.winId())), attr, ctypes.byref(v), 4)
            except (OSError, AttributeError):
                pass

    # ----- barra lateral: con la ventana estrecha se queda solo con los iconos
    def side_text(self, b, text):
        b.setProperty("full", text)
        b.setText("" if self.compact else text)
        b.setToolTip(text.strip() if self.compact else "")

    def side_buttons(self):
        return self.side.findChildren(QPushButton)

    def set_compact(self, on):
        if on == self.compact:
            return
        self.compact = on
        self.side.setFixedWidth(SIDE_NARROW if on else SIDE_WIDE)
        self.brand.setVisible(not on)
        c = self.colors()
        self.update_btn.setIcon(style.icon("girar", c["onaccent"]) if on else QIcon())
        for b in self.side_buttons():
            b.setProperty("compact", on)
            self.side_text(b, b.property("full") or "")
            b.style().unpolish(b)
            b.style().polish(b)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.set_compact(self.width() < COMPACT_BELOW)

    def goto(self, key):
        self.nav[key][0].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        self.pages[key].shown()

    def badge(self):
        if "siguiendo" not in self.nav:
            return
        n = self.store.q("select count(*) n from items where status in ('activa','espera')")[0]["n"]
        w = self.store.q("select count(*) n from seen where isnew=1")[0]["n"]
        for k, c in (("inicio", n), ("siguiendo", w)):
            b, name = self.nav[k]
            self.side_text(b, f"  {name}" + (f"  ({c})" if c else ""))

    def ask(self, text):
        b = QMessageBox(QMessageBox.Question, core.APP, text, parent=self)
        yes = b.addButton(tr('Sí'), QMessageBox.YesRole)
        b.addButton(tr('Cancelar'), QMessageBox.RejectRole)
        b.exec()
        return b.clickedButton() is yes

    def enqueue(self, entries, options, at=0):
        if not entries:
            return False
        done = {i["url"] for i in self.store.q("select url, options from items where status<>'error'")
                if json.loads(i["options"])["mode"] == options["mode"]}
        rep = [e for e in entries if e["url"] in done]
        if rep and not options.get("start") and not options.get("end"):
            text = tr('Ya tienes esta descarga. ¿Descargarla otra vez?') if len(entries) == 1 else \
                trf('{0} de {1} ya están en Atrapa. ¿Descargarlos otra vez? Si cancelas, bajaré solo los nuevos.', len(rep), len(entries))
            if not self.ask(text):
                entries = [e for e in entries if e["url"] not in done]
        if entries:
            self.m.add(entries, options, at)
        return bool(entries)

    def play(self, files):
        files = [f for f in ([files] if isinstance(files, str) else files) if Path(f).exists()]
        if not files:
            return QMessageBox.information(self, core.APP, tr('El archivo ya no está en su carpeta.'))
        try:
            Player(files, self).show()
        except ImportError:
            QDesktopServices.openUrl(QUrl.fromLocalFile(files[0]))

    def toast(self, title, text):
        if self.s["notify"]:
            self.tray.showMessage(title, text, style.logo(), 5000)

    def on_finished(self, i):
        it = self.store.item(i)
        if it:
            self.toast(tr('Descarga completada') if it["status"] == "lista" else tr('La descarga ha fallado'), it["title"])

    def watch_network(self):
        try:
            N = QNetworkInformation
            if not N.loadBackendByFeatures(N.Feature.TransportMedium):
                return
            n = self.net_info = N.instance()
            check = lambda *_: self.m.set_mobile(n.transportMedium() == N.TransportMedium.Cellular or n.isMetered())
            n.transportMediumChanged.connect(check)
            n.isMeteredChanged.connect(check)
            check()
        except (AttributeError, RuntimeError):
            pass

    def on_clip(self):
        # Un respiro: algunos programas tardan un instante en soltar el portapapeles.
        QTimer.singleShot(120, self.read_clip)

    def read_clip(self):
        t = QGuiApplication.clipboard().text()[:4000].strip()
        if t == self.own_copy:
            return
        self.own_copy = ""
        site = self.s["clipboard"] and site_of(t)
        if not site:
            return
        self.clips = [t] + [x for x in self.clips if x != t][:9]
        self.pages["inicio"].clip_count()
        now = time.time()
        if now < self.quiet_until or (t == self.last_clip[0] and now - self.last_clip[1] < 3):
            return
        self.last_clip = t, now
        self.popup.offer(t, site)

    def copy(self, text):
        self.own_copy = text          # lo copia la propia Atrapa: no hay que avisar
        QGuiApplication.clipboard().setText(text)

    def mute(self, seconds):
        self.quiet_until = time.time() + seconds

    def have(self, url, mode):
        return any(json.loads(i["options"])["mode"] == mode for i in
                   self.store.q("select options from items where url=? and status<>'error'", url))

    def paste_go(self):
        self.goto("inicio")
        self.pages["inicio"].open_url(QGuiApplication.clipboard().text()[:20000])

    def dragEnterEvent(self, e):
        if core.find_urls(e.mimeData().text()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.goto("inicio")
        self.pages["inicio"].open_url("\n".join(core.find_urls(e.mimeData().text())))

    def front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def show_update(self):
        new = self.updater.new
        self.side_text(self.update_btn, trf('Actualizar a la {0}', new['version']) if new else "")
        self.update_btn.setVisible(bool(new))

    def leave_for(self, program, args):
        """Cierra Atrapa y abre lo que toca: la versión nueva o el instalador. Las descargas siguen al volver."""
        self.after, self.going_on = (program, args), True
        self.quit()

    def uninstall(self):
        # unins000.exe: el instalador de la 2.7 en adelante; Desinstalar.exe: el de antes.
        exe = next((p for p in (core.ROOT / "unins000.exe", core.ROOT / "Desinstalar.exe") if p.exists()), None)
        if not exe:
            return QMessageBox.information(self, core.APP, tr('No encuentro el desinstalador. Quita Atrapa desde Configuración de Windows > Aplicaciones.'))
        if Goodbye(self).exec() == QDialog.Accepted:
            self.after = str(exe), []
            self.quit()

    def quit(self):
        self.quitting = True
        self.close()

    def closeEvent(self, e):
        if self.s["tray"] and not self.quitting and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            e.ignore()
            self.hide()
            if not getattr(self, "told", False):
                self.told = True
                self.toast(tr('Atrapa sigue abierto'), tr('Está en la bandeja, junto al reloj. Desde ahí puedes salir.'))
            return
        busy = self.m.live or self.pages["estudio"].c.p
        if busy and not self.going_on and not self.ask(tr('Hay trabajos en marcha. ¿Salir? Las descargas se podrán reanudar; las conversiones se pierden.')):
            self.quitting, self.after = False, None
            return e.ignore()
        self.pages["estudio"].c.stop()
        for j in [self.pages["inicio"].job, *self.pages["siguiendo"].jobs.values()]:
            if j:
                j.cancel()
        self.popup.leave()
        # Si se está actualizando el motor, cerrar espera a que acabe: mejor sin una ventana congelada a la vista.
        self.hide()
        self.tray.hide()
        if self.after and getattr(self, "srv", None):
            self.srv.close()              # la copia que se abrirá después ya no encuentra a esta
        live = list(self.m.live) if self.going_on else []
        self.m.shutdown()
        for i in live:
            self.store.update(i, status="espera")
        self.tray.hide()
        e.accept()
        if self.after:
            QProcess.startDetached(*self.after, str(Path.home()))
        QApplication.quit()


def main():
    if core.WIN:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Atrapa.Escritorio")
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    if not core.Settings()["hw"]:
        os.environ["QT_FFMPEG_DECODING_HW_DEVICE_TYPES"] = ","      # lista vacía: todo por procesador
    app = QApplication(sys.argv)
    app.setApplicationName(core.APP)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    # Una sola copia abierta: la segunda trae la primera al frente.
    name = "atrapa-" + str(core.DATA).replace("\\", "_").replace("/", "_").replace(":", "")
    updated = "--actualizado" in sys.argv
    restart = updated or "--reinicio" in sys.argv    # tras actualizar o cambiar de idioma, se espera a que se cierre la anterior
    for _ in range(40 if restart else 1):
        sock = QLocalSocket()
        sock.connectToServer(name)
        if not sock.waitForConnected(300):
            break
        sock.disconnectFromServer()
        if restart:
            time.sleep(.3)
    else:
        return 0
    QLocalServer.removeServer(name)
    srv = QLocalServer()
    srv.setSocketOptions(QLocalServer.UserAccessOption)
    srv.listen(name)
    visible = "--bandeja" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable()
    intro = None
    if visible and not restart and core.Settings()["intro"]:
        # La animación sale ya, mientras se prepara la ventana; empieza a moverse cuando la ventana está lista.
        from .intro import Intro
        intro = Intro(core.Settings())
        intro.show()
        app.processEvents()
    w = Window()
    w.srv = srv
    w.informe.escucha()
    srv.newConnection.connect(lambda: (srv.nextPendingConnection().deleteLater(), w.front()))
    if intro:
        intro.done.connect(lambda: w.isVisible() or w.show())
        intro.start()
    elif visible:
        w.show()
    if updated:
        w.toast(tr('Atrapa actualizado'), trf('Ya tienes la versión {0}.', core.VERSION))
    if visible:
        QTimer.singleShot(4000, lambda: preguntar(w))   # con la animación del logo ya terminada
    import shutil
    QTimer.singleShot(20000, lambda: [shutil.rmtree(p, ignore_errors=True) for p in (core.ROOT / "atrapa.anterior", core.DATA / "actualizacion")])
    return app.exec()
