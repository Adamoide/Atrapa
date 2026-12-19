"""Inicio: enlace, opciones rápidas y la lista con todo lo descargado."""
from .widgets import *

SORTS = [(tr('Más recientes'), "nuevas", "id desc"), (tr('Más antiguas'), "viejas", "id"), (tr('Título'), "titulo", "title collate nocase"),
         (tr('Más grandes'), "tamano", "size desc"), (tr('Más largas'), "duracion", "duration desc")]
STATES = [(tr('Cualquiera'), "1"), (tr('En curso'), "status in ('activa','espera','pausada','programada')"),
          (tr('Completadas'), "status='lista'"), (tr('Con error'), "status='error'")]
MODE = "json_extract(options,'$.mode')"
TABS = [(tr('Todas'), "1"), (tr('Vídeo'), MODE + "='video'"), (tr('Audio'), MODE + "='audio'"), (tr('Listas'), "json_extract(options,'$.list') is not null")]
PRIMARY = {"activa": ("pausa", tr('Pausar')), "espera": ("pausa", tr('Pausar')), "programada": ("play", tr('Empezar ya')), "pausada": ("play", tr('Reanudar')),
           "error": ("repetir", tr('Reintentar')), "lista": ("play", tr('Reproducir'))}


class Items(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.rows, self.pos, self.checked = [], {}, set()

    def rowCount(self, _p=QModelIndex()):
        return len(self.rows)

    def data(self, ix, role):
        if ix.isValid() and role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            it = self.rows[ix.row()]
            return it["title"] if role == Qt.DisplayRole else f"{it['title']}, {STATUS[it['status']]}"

    @staticmethod
    def prep(it):
        it["o"] = json.loads(it["options"])
        return it

    def load(self, rows):
        self.beginResetModel()
        self.rows = [self.prep(r) for r in rows]
        self.pos = {r["id"]: n for n, r in enumerate(self.rows)}
        self.checked &= set(self.pos)
        self.endResetModel()

    def touch(self, id_, it=None):
        n = self.pos.get(id_)
        if n is not None:
            if it:
                self.rows[n] = self.prep(it)
            self.dataChanged.emit(self.index(n), self.index(n))


class ListView(QListView):
    """Lista dibujada a mano: va fluida aunque haya miles de descargas."""
    H = 82

    def __init__(self, page):
        super().__init__()
        self.page, self.items, self.hover = page, Items(), (None, None)
        self.setModel(self.items)
        self.setItemDelegate(RowPainter(self))
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.verticalScrollBar().setSingleStep(28)
        page.app.thumbs.ready.connect(lambda _u: self.viewport().update())

    @staticmethod
    def zones(r):
        y = r.center().y()
        z = {"marcar": QRect(r.left() + 14, y - 9, 19, 19), "mini": QRect(r.left() + 46, r.top() + 10, 110, 62)}
        x = r.right() - 16
        for n in ("mas", "carpeta", "estudio", "accion"):
            x -= 36
            z[n] = QRect(x, y - 17, 34, 34)
        return z

    def at(self, pos):
        ix = self.indexAt(pos)
        if not ix.isValid():
            return None, None
        it, r = self.items.rows[ix.row()], self.visualRect(ix)
        for n, z in self.zones(r).items():
            if z.adjusted(-6, -6, 6, 6).contains(pos) if n == "marcar" else z.contains(pos):
                if n in ("carpeta", "estudio") and it["status"] != "lista":
                    break
                return ix.row(), n
        return ix.row(), "fila"

    def mouseMoveEvent(self, e):
        h = self.at(e.position().toPoint())
        if h != self.hover:
            self.hover = h
            self.viewport().setCursor(Qt.PointingHandCursor if h[1] not in (None, "fila") else Qt.ArrowCursor)
            self.viewport().update()

    def leaveEvent(self, e):
        self.hover = (None, None)
        self.viewport().update()

    def viewportEvent(self, e):
        if e.type() == QEvent.ToolTip:
            n, z = self.at(e.pos())
            t = ""
            if n is not None:
                it = self.items.rows[n]
                t = {"accion": PRIMARY[it["status"]][1], "mini": PRIMARY[it["status"]][1], "carpeta": tr("Mostrar en la carpeta"),
                     "estudio": tr("Convertir o recortar"), "mas": tr("Más acciones"), "marcar": tr("Seleccionar")}.get(z) or \
                    (it["error"] if it["status"] == "error" else it["title"])
            QToolTip.showText(e.globalPos(), t.replace("<", "‹"), self)
            return True
        return super().viewportEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        n, z = self.at(e.position().toPoint())
        if n is None:
            return
        it = self.items.rows[n]
        if e.button() == Qt.RightButton or z == "mas":
            self.page.menu(it, e.globalPosition().toPoint())
        elif e.button() == Qt.LeftButton:
            self.do(it, z)

    def mouseDoubleClickEvent(self, e):
        n, z = self.at(e.position().toPoint())
        if z == "fila" and self.items.rows[n]["status"] == "lista":
            self.page.primary(self.items.rows[n])

    def do(self, it, z):
        if z == "marcar":
            self.items.checked ^= {it["id"]}
            self.page.picked_changed()
        elif z in ("accion", "mini"):
            self.page.primary(it)
        elif z == "carpeta":
            reveal(it["file"])
        elif z == "estudio":
            self.page.to_studio([it])

    def keyPressEvent(self, e):
        ix = self.currentIndex()
        if ix.isValid():
            it = self.items.rows[ix.row()]
            if e.key() == Qt.Key_Space:
                return self.do(it, "marcar")
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                return self.page.primary(it)
            if e.key() == Qt.Key_Delete:
                return self.page.m.remove(it["id"])
            if e.key() == Qt.Key_Menu:
                return self.page.menu(it, self.viewport().mapToGlobal(self.visualRect(ix).center()))
        super().keyPressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.items.rows:
            p = QPainter(self.viewport())
            p.setPen(QColor(self.page.app.colors()["dim"]))
            p.drawText(self.viewport().rect(), Qt.AlignCenter | Qt.TextWordWrap, self.page.empty_text())


class RowPainter(QStyledItemDelegate):
    def __init__(self, view):
        super().__init__(view)
        self.view, self.scaled = view, {}

    def sizeHint(self, _o, _i):
        return QSize(100, ListView.H)

    def paint(self, p, opt, ix):
        v, page = self.view, self.view.page
        it, r, c = v.items.rows[ix.row()], opt.rect, page.app.colors()
        s, live, z = it["status"], page.m.live.get(it["id"]), v.zones(opt.rect)
        hover = v.hover[1] if v.hover[0] == ix.row() else None
        checked = it["id"] in v.items.checked
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if checked or hover:
            p.fillRect(r, QColor(c["sel"] if checked else c["hover"]))
        p.setPen(QColor(c["line"]))
        p.drawLine(r.left() + 14, r.bottom(), r.right() - 14, r.bottom())
        if opt.state & QStyle.State_HasFocus and v.hasFocus():
            p.setPen(QPen(QColor(c["accent"]), 1))
            p.drawRoundedRect(QRectF(r).adjusted(1.5, 1.5, -1.5, -2.5), 7, 7)
        # casilla
        p.setPen(QPen(QColor(c["accent"] if checked or hover == "marcar" else c["dim"]), 1.4))
        p.setBrush(QColor(c["accent"]) if checked else Qt.NoBrush)
        p.drawRoundedRect(QRectF(z["marcar"]), 5, 5)
        if checked:
            style.icon("hecho", c["onaccent"]).paint(p, z["marcar"].adjusted(2, 2, -2, -2))
        # miniatura
        m = z["mini"]
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(m), 7, 7)
        p.save()
        p.setClipPath(clip)
        pm = page.app.thumbs.get(it["thumb"])
        if pm:
            key = it["thumb"], p.device().devicePixelRatioF()
            if key not in self.scaled:
                if len(self.scaled) > 300:
                    self.scaled.clear()
                self.scaled[key] = cover(pm, m.width(), m.height(), key[1])
            p.drawPixmap(m.topLeft(), self.scaled[key])
        else:
            p.fillRect(m, QColor(c["line"]))
            style.icon("audio" if it["o"]["mode"] == "audio" else "video", c["dim"]).paint(p, QRect(m.center().x() - 13, m.center().y() - 13, 27, 27))
        if hover == "mini":
            p.fillRect(m, QColor(0, 0, 0, 130))
            style.icon(PRIMARY[s][0], "#FFFFFF").paint(p, QRect(m.center().x() - 13, m.center().y() - 13, 27, 27))
        p.restore()
        small = QFont(opt.font)
        small.setPixelSize(12)
        small.setWeight(QFont.DemiBold)
        dur = fmt_time(it["duration"])
        if dur:
            w = QFontMetrics(small).horizontalAdvance(dur) + 10
            b = QRect(m.right() - w - 3, m.bottom() - 20, w, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 195))
            p.drawRoundedRect(b, 4, 4)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(small)
            p.drawText(b, Qt.AlignCenter, dur)
        # textos
        left, stat_w = m.right() + 16, 124
        stat = QRect(z["accion"].left() - stat_w - 14, r.top(), stat_w, r.height())
        wide = stat.left() - left - 14
        big = QFont(opt.font)
        big.setPixelSize(15)
        big.setWeight(QFont.DemiBold)
        p.setFont(big)
        p.setPen(QColor(c["text"]))
        p.drawText(QRect(left, r.top() + 12, wide, 22), Qt.AlignVCenter, QFontMetrics(big).elidedText(it["title"], Qt.ElideRight, wide))
        pct = live["pct"] if live else it["progress"] or 0
        bits, color = self.meta(it, live, s), c["dim"]
        if s == "error":
            bits, color = [it["error"].split("\n")[0]], c["bad"]
        norm = QFont(opt.font)
        norm.setPixelSize(13)
        p.setFont(norm)
        p.setPen(QColor(color))
        p.drawText(QRect(left, r.top() + 35, wide, 19), Qt.AlignVCenter, QFontMetrics(norm).elidedText("  ·  ".join(bits), Qt.ElideRight, wide))
        if s in ("activa", "pausada"):
            bar = QRectF(left, r.top() + 62, wide, 5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["line"]))
            p.drawRoundedRect(bar, 2.5, 2.5)
            p.setBrush(QColor(c["accent"] if live else c["dim"]))
            if pct > .5:
                p.drawRoundedRect(QRectF(bar.left(), bar.top(), max(5, bar.width() * pct / 100), 5), 2.5, 2.5)
        # estado
        if s in ("activa", "pausada"):
            f = QFont(opt.font)
            f.setPixelSize(20)
            f.setWeight(QFont.Bold)
            p.setFont(f)
            p.setPen(QColor(c["text"] if live else c["dim"]))
            p.drawText(stat, Qt.AlignVCenter | Qt.AlignRight, f"{pct:.0f} %")
        else:
            p.setFont(small)
            col = QColor({"lista": c["good"], "error": c["bad"]}.get(s, c["dim"]))
            p.setPen(col)
            p.drawText(stat, Qt.AlignVCenter | Qt.AlignRight, STATUS[s])
            tw = QFontMetrics(small).horizontalAdvance(STATUS[s])
            if s == "lista":
                style.icon("hecho", col.name()).paint(p, QRect(stat.right() - tw - 22, stat.center().y() - 7, 16, 16))
        # botones
        for n, ic in (("accion", PRIMARY[s][0]), ("estudio", "estudio"), ("carpeta", "carpeta"), ("mas", "mas")):
            if n in ("carpeta", "estudio") and s != "lista":
                continue
            if hover == n:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["line"]))
                p.drawRoundedRect(QRectF(z[n]), 8, 8)
            style.icon(ic, c["accent"] if hover == n else c["dim"]).paint(p, z[n].adjusted(8, 8, -8, -8))
        p.restore()

    @staticmethod
    def meta(it, live, s):
        o = it["o"]
        bits = [o["format"].upper()]
        if o["mode"] == "audio":
            if o["format"] in ("mp3", "m4a", "opus"):
                bits.append(o.get("rate", "320") + " kbps")
        else:
            bits.append(it["detail"] or (tr('Calidad máxima') if o["quality"] == "max" else trf('Hasta {0}p', o['quality'])))
        if live:
            bits.insert(0, live["stage"])
            if live["speed"]:
                bits.append(fmt_size(live["speed"]) + "/s")
            if live["eta"]:
                bits.append(trf('quedan {0}', fmt_time(live["eta"])))
        elif s == "lista":
            bits.append(fmt_size(it["size"]))
        elif s == "programada":
            bits.insert(0, time.strftime(tr('%d/%m/%Y a las %H:%M'), time.localtime(it["start_at"])))
        if it["channel"] and not live:
            bits.append(it["channel"])
        return bits


class Batch(QDialog):
    def __init__(self, page, text=""):
        super().__init__(page)
        self.setWindowTitle(tr('Descargar por lotes'))
        self.resize(620, 400)
        self.page = page
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.addWidget(label(tr('Pega todos los enlaces que quieras'), "h2"))
        v.addWidget(label(tr('Se descargarán con el formato y la carpeta elegidos en Inicio.'), "dim", True))
        self.box = QPlainTextEdit(placeholderText="https://…\nhttps://…")
        self.box.textChanged.connect(self.count)
        v.addWidget(self.box, 1)
        self.msg, self.ok = label("", "dim", True), button(tr('Descargar'), self.go, True)
        h = row(self.msg, button(tr('Cancelar'), self.reject), self.ok)
        h.setStretch(0, 1)
        v.addLayout(h)
        self.box.setPlainText(text)
        self.count()

    def count(self):
        found = core.find_urls(self.box.toPlainText())
        self.urls = [u for u in found if not core.is_list(u)]
        skipped = len(found) - len(self.urls)
        self.msg.setText(tr('Las listas y los canales se abren de uno en uno desde Inicio, para elegir sus vídeos.') if skipped else "")
        self.ok.setText(trf('Descargar {0}', len(self.urls)) if self.urls else tr('Descargar'))
        self.ok.setEnabled(bool(self.urls))

    def go(self):
        es = [dict(url=u, title=u) for u in self.urls]
        o = self.page.options()
        if len(es) > 1 and not self.page.s["near_quality"]:
            o["exact"] = True
        if self.page.app.enqueue(es, o):
            self.accept()


class Home(Page):
    def __init__(self, app):
        super().__init__(app, None, None)
        self.v.setContentsMargins(24, 20, 24, 20)
        self.v.setSpacing(14)
        self.job, self.one, self.entries, self.list_title, self.then = None, None, [], "", False
        self.url, self.text_before = "", ""
        self._top()
        self.stack = QStackedWidget()
        self.stack.addWidget(self._library())
        self.stack.addWidget(self._results())
        self.v.addWidget(self.stack, 1)
        self.m.listed.connect(self.reload)
        self.m.changed.connect(self.change)
        self.m.progress.connect(lambda i: self.list.items.touch(i, self.store.item(i)))
        self.app.thumbs.ready.connect(self.thumb_ready)
        self.reload()

    # ----- parte de arriba
    def _top(self):
        f, v = card()
        v.setSpacing(12)
        self.urlbox = QFrame(objectName="urlbox")
        self.urlbox.setFixedHeight(68)
        self.edit = QLineEdit(placeholderText=tr('Pega un enlace o escribe qué buscar en YouTube'))
        self.edit.textEdited.connect(self.edited)
        self.edit.returnPressed.connect(self.press)
        self.auto_timer = QTimer(self, singleShot=True, interval=250, timeout=lambda: self.analyze(self.auto.isChecked()))
        self.pic, self.title, self.sub = QLabel(), label("", "h2"), label("", "dim")
        self.pic.setFixedSize(96, 54)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.prev = QWidget()
        pv = QVBoxLayout()
        pv.setSpacing(1)
        pv.addStretch()
        pv.addWidget(self.title)
        pv.addWidget(self.sub)
        pv.addStretch()
        ph = row(self.pic, pv)
        ph.setStretch(1, 1)
        ph.setSpacing(14)
        self.prev.setLayout(ph)
        self.x = QToolButton(objectName="flat", toolTip=tr('Borrar el enlace'))
        self.x.setAccessibleName(tr('Borrar el enlace'))
        self.x.clicked.connect(self.clear)
        h = row(self.edit, self.prev, self.x, margins=(14, 5, 8, 5))
        h.setStretch(0, 1)
        h.setStretch(1, 1)
        self.urlbox.setLayout(h)
        self.go = button(tr('Descargar'), self.press)
        self.go.setObjectName("go")
        self.go.setFixedSize(180, 68)
        self.go.setIconSize(QSize(22, 22))
        self.copied = self._tool(tr('Copiados'), tr('Enlaces que has copiado hace poco'))
        self.copied.clicked.connect(self.show_copied)
        self.batch = self._tool(tr('Lotes'), tr('Descargar muchos enlaces a la vez'))
        self.batch.clicked.connect(lambda: Batch(self).exec())
        h = row(self.urlbox, self.go, self.copied, self.batch)
        h.setStretch(0, 1)
        v.addLayout(h)

        self.auto = Switch(self.app, self.s["auto"])
        self.auto.setAccessibleName(tr('Descarga automática'))
        self.auto.toggled.connect(lambda on: self.s.put("auto", on))
        tip = tr('Al pegar el enlace de un vídeo, empieza a descargarlo sin preguntar')
        auto_l = label(tr('Descarga automática'), "h3")
        auto_l.setToolTip(tip)
        self.auto.setToolTip(tip)
        self.opt = Options(self.s)
        self.folder = button("", self.folder_menu, tip=tr('Carpeta de destino'))
        self.folder.setMaximumWidth(240)
        self.more = QPushButton(tr(' Más opciones'), checkable=True)
        self.more.setCursor(Qt.PointingHandCursor)
        v.addLayout(row(self.auto, auto_l, self.opt, self.folder, self.more, None))
        self.start, self.end = QLineEdit(placeholderText=tr('Desde 0:00')), QLineEdit(placeholderText=tr('Hasta el final'))
        for w in (self.start, self.end):
            w.setFixedWidth(120)
        self.later = QCheckBox(tr('Programar'))
        self.when = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self.when.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.when.setCalendarPopup(True)
        self.when.hide()
        self.later.toggled.connect(self.when.setVisible)
        self.many = QSpinBox(minimum=1, maximum=8, value=self.s["concurrent"], toolTip=tr('Cuántas se descargan al mismo tiempo'))
        self.many.valueChanged.connect(lambda n: (self.s.put("concurrent", n), self.m.pump()))
        self.extra = QWidget()
        h = row(label(tr('Descargas a la vez')), self.many, self.opt.subs, label(tr('Recortar')), self.start, self.end, self.later, self.when, None)
        h.setSpacing(12)
        self.extra.setLayout(h)
        self.extra.hide()
        self.more.toggled.connect(self.extra.setVisible)
        v.addWidget(self.extra)
        self.msg = label("", "dim", True)
        self.msg.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.msg.hide()
        self.bar = QProgressBar(maximum=0)
        self.bar.hide()
        v.addWidget(self.bar)
        v.addWidget(self.msg)
        self.v.addWidget(f)
        self.prev.hide()
        self.x.hide()
        self.folder_label()

    def _tool(self, text, tip):
        b = QToolButton(text=text, toolTip=tip)
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setIconSize(QSize(24, 24))
        b.setFixedSize(112, 68)
        b.setCursor(Qt.PointingHandCursor)
        return b

    def restyle(self):
        c = self.app.colors()
        self.go.setIcon(style.icon("bajar", c["onaccent"]))
        for b, n in ((self.copied, "copiados"), (self.batch, "lotes"), (self.x, "cerrar"), (self.folder, "carpeta"), (self.more, "opciones"),
                     (self.tools, "mas"), (self.back, "volver")):
            b.setIcon(style.icon(n, c["dim"]))
        self.find_icon.setIcon(style.icon("buscar", c["dim"]))
        self.list.viewport().update()
        self.auto.update()

    def clip_count(self):
        n = len(self.app.clips)
        self.copied.setText(trf('Copiados ({0})', n) if n else tr('Copiados'))

    def show_copied(self):
        m = QMenu(self)
        for u in self.app.clips:
            m.addAction(u if len(u) < 80 else u[:77] + "…", lambda u=u: self.open_url(u)).setToolTip(u)
        if not self.app.clips:
            m.addAction(tr('Aquí verás los enlaces de vídeo que copies')).setEnabled(False)
        m.exec(self.copied.mapToGlobal(self.copied.rect().bottomLeft()))

    def folder_label(self):
        f = self.s["quick_folder"]
        self.folder.setText(" " + (Path(f).name or f if f else Path(self.s["folder"]).name))
        self.folder.setToolTip(tr('Guardar en: ') + (f or self.s["folder"]))

    def folder_menu(self):
        m = QMenu(self)
        m.addAction(trf('{0} (la de siempre)', Path(self.s['folder']).name), lambda: self.set_folder(""))
        for f in self.s["recent_folders"]:
            m.addAction(f, lambda f=f: self.set_folder(f))
        m.addSeparator()
        m.addAction(tr('Elegir otra carpeta…'), self.pick_folder)
        m.exec(self.folder.mapToGlobal(self.folder.rect().bottomLeft()))

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr('Guardar en'), self.s["quick_folder"] or self.s["folder"])
        if d:
            self.s.put("recent_folders", [d] + [x for x in self.s["recent_folders"] if x != d][:7])
            self.set_folder(d)

    def set_folder(self, f):
        self.s.put("quick_folder", f)
        self.folder_label()

    def say(self, text, kind="dim"):
        self.msg.setObjectName(kind)
        self.msg.setStyleSheet("/**/")
        self.msg.setText(text)
        self.msg.setVisible(bool(text))

    # ----- buscar y descargar
    def edited(self, t):
        pasted = len(t) - len(self.text_before) >= 8
        self.text_before = t
        self.x.setVisible(bool(t))
        self.auto_timer.stop()
        if pasted and core.find_urls(t):
            self.auto_timer.start()

    def open_url(self, text, auto=None):
        if self.job:
            self.stop()
        self.clear()
        self.edit.setText(" ".join(text.split()))
        self.x.show()
        self.analyze(self.auto.isChecked() if auto is None else auto)

    def clear(self):
        if self.job:
            self.stop()
        self.auto_timer.stop()
        self.one = None
        self.edit.clear()
        self.text_before = ""
        self.edit.show()
        self.prev.hide()
        self.x.hide()
        self.say("")
        self.stack.setCurrentIndex(0)
        self.go_text()

    def go_text(self):
        self.go.setText(" " + (tr('Cancelar') if self.job else tr('Descargar')))

    def stop(self):
        self.job.cancel()
        self.job = None
        self.bar.hide()
        self.go_text()

    def press(self):
        if self.job:
            self.stop()
            return self.say(tr('Cancelado.'))
        if self.one:
            return self.download([self.one])
        if not self.edit.text().strip():
            t = QGuiApplication.clipboard().text()[:20000]
            if not core.find_urls(t):
                self.edit.setFocus()
                return self.say(tr('Pega un enlace o escribe qué quieres buscar.'))
            self.edit.setText(" ".join(t.split()))
            self.x.show()
        self.analyze(True)

    def analyze(self, then=False, whole=False):
        self.auto_timer.stop()
        if self.job:
            self.stop()
        text = self.edit.text().strip() or self.url
        urls = core.find_urls(text)
        if len(urls) > 1:
            self.clear()
            return Batch(self, "\n".join(urls)).exec()
        self.then, self.one = then, None
        self.url = urls[0] if urls else ""
        target = core.normalize((core.list_url(self.url) if whole else None) or self.url) if urls else "ytsearch25:" + text
        self.say(tr('Buscando…') if not urls else tr('Leyendo el enlace…'))
        self.bar.show()
        self.job = core.look(self.s, target, self)
        self.job.done.connect(self.got)
        self.job.failed.connect(self.fail)
        self.go_text()

    def fail(self, e):
        self.job = None
        self.bar.hide()
        self.go_text()
        self.say(e, "bad")

    def got(self, d):
        self.job = None
        self.bar.hide()
        self.go_text()
        self.say("")
        if d.get("_type") == "playlist":
            es = [x for x in (entry(e, d) for e in d.get("entries") or [] if e) if core.is_url(x["url"])]
            if not es:
                return self.say(tr('No he encontrado vídeos.'), "bad")
            search = d.get("extractor_key") == "YoutubeSearch"
            if len(es) > 1 or search:
                return self.show_many("" if search else d.get("title") or tr('Lista'), es, not search)
            return self.show_one(es[0])
        self.show_one(entry(d), d.get("is_live"))

    def show_one(self, e, live=False):
        self.one = e
        if self.then and not live:
            return self.download([e])
        self.title.setText(e["title"])
        self.title.setToolTip(e["title"])
        self.sub.setText("  ·  ".join(x for x in (e["channel"], fmt_time(e["duration"])) if x) or e["url"])
        self.set_pic()
        self.edit.hide()
        self.prev.show()
        self.x.show()
        if live:
            self.say(tr('Es un directo: se grabará desde que pulses Descargar hasta que termine.'))

    def set_pic(self):
        p = self.app.thumbs.get(self.one["thumb"])
        c = self.app.colors()
        self.pic.setAlignment(Qt.AlignCenter)
        self.pic.setPixmap(cover(p, 96, 54, self.devicePixelRatioF()) if p else style.icon("video", c["dim"]).pixmap(28, 28))

    def options(self):
        o = self.opt.value()
        if self.s["quick_folder"]:
            o["folder"] = self.s["quick_folder"]
        return o

    def refresh(self):
        """Vuelve a leer los ajustes tras importarlos o restablecerlos."""
        s = self.s
        self.auto.setChecked(s["auto"])
        self.many.setValue(s["concurrent"])
        video = s["last_mode"] == "video"
        self.opt.choose(s["last_mode"], s["container" if video else "audio_format"], s["last_quality" if video else "last_rate"])
        self.opt.subs.setChecked(s["subs"])
        self.folder_label()

    def download(self, es, title=""):
        o = self.options()
        if title:
            o["list"] = title
        if len(es) > 1 and not self.s["near_quality"]:
            o["exact"] = True
        try:
            if len(es) == 1:
                o["start"], o["end"] = core.parse_time(self.start.text()), core.parse_time(self.end.text())
                if o["end"] is not None and o["end"] <= (o["start"] or 0):
                    raise ValueError(tr('El final del recorte debe ir después del principio.'))
        except ValueError as e:
            self.more.setChecked(True)
            return self.say(str(e), "bad")
        at = self.when.dateTime().toSecsSinceEpoch() if self.later.isChecked() else 0
        whole = core.list_url(self.url) if len(es) == 1 and not title else None
        if not self.app.enqueue(es, o, at):
            return
        self.start.clear()
        self.end.clear()
        self.later.setChecked(False)
        self.clear()
        self.tabs[0].setChecked(True)
        self.state.setCurrentIndex(0)
        self.find.clear()
        self.reload()
        self.list.scrollToTop()
        if whole:
            self.url = whole
            self.say(tr('Este vídeo pertenece a una lista. Para bajarla entera, pega el enlace de la lista: ') + whole)

    # ----- lista de descargas
    def _library(self):
        f = QFrame(objectName="card")
        v = QVBoxLayout(f)
        v.setContentsMargins(2, 4, 2, 2)
        v.setSpacing(0)
        self.tabs, group = [], QButtonGroup(self)
        bar = row(margins=(14, 4, 12, 6))
        for n, _w in TABS:
            b = QPushButton(n, objectName="tab", checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda *_: self.reload())
            group.addButton(b)
            self.tabs.append(b)
            bar.addWidget(b)
        self.tabs[0].setChecked(True)
        self.find = QLineEdit(placeholderText=tr('Buscar'), clearButtonEnabled=True)
        self.find.setMaximumWidth(230)
        self.find.setMinimumWidth(170)
        self.find_icon = self.find.addAction(QIcon(), QLineEdit.LeadingPosition)
        self.find.textChanged.connect(self.reload)
        self.sort = combo([(a, b) for a, b, _c in SORTS], self.s["sort"])
        self.sort.currentIndexChanged.connect(lambda *_: (self.s.put("sort", self.sort.currentData()), self.reload()))
        self.state = combo(STATES)
        self.state.currentIndexChanged.connect(self.reload)
        self.tools = QPushButton(toolTip=tr('Más acciones'))
        self.tools.setFixedWidth(40)
        self.tools.setStyleSheet("padding: 7px 0;")
        self.state.setToolTip(tr('Filtrar por estado'))
        self.sort.setToolTip(tr('Ordenar'))
        self.tools.setAccessibleName(tr('Más acciones'))
        self.tools.clicked.connect(self.tools_menu)
        bar.addStretch()
        for w in (self.find, self.state, self.sort, self.tools):
            bar.addWidget(w)
        v.addLayout(bar)
        self.picked = QFrame(objectName="picked")
        self.picked_n = label("", "h3")
        self.picked.setLayout(row(self.picked_n, None, button(tr('Todas'), self.pick_all), button(tr('Reproducir'), lambda: self.app.play(self.files())),
                                  button(tr('Convertir'), lambda: self.to_studio(self.chosen())), button(tr('Quitar de la lista'), self.remove_picked),
                                  button(tr('A la papelera'), lambda: self.trash(self.chosen())), button(tr('Cancelar'), self.unpick), margins=(12, 5, 8, 5)))
        self.picked.hide()
        v.addWidget(self.picked)
        self.list = ListView(self)
        v.addWidget(self.list, 1)
        return f

    def empty_text(self):
        if self.find.text() or self.state.currentIndex() or not self.tabs[0].isChecked():
            return tr('No hay descargas que coincidan.')
        return tr('Aquí aparecerán tus descargas.\nPega un enlace arriba para empezar.')

    def reload(self, *_):
        tab = next(n for n, b in enumerate(self.tabs) if b.isChecked())
        t = f"%{self.find.text()}%"
        order = next(o for _a, b, o in SORTS if b == self.sort.currentData())
        pos = self.list.verticalScrollBar().value()
        self.list.items.load(self.store.q(f"select * from items where {TABS[tab][1]} and {self.state.currentData()} "
                                          f"and (title like ? or channel like ?) order by {order}", t, t))
        self.list.doItemsLayout()
        self.list.verticalScrollBar().setValue(pos)
        for b, (name, where) in zip(self.tabs, TABS):
            n = self.store.q(f"select count(*) n from items where {where}")[0]["n"]
            b.setText(f"{name}  {n}" if n else name)
        self.picked_changed()
        self.app.badge()

    def change(self, i):
        if self.state.currentIndex():
            QTimer.singleShot(0, self.reload)
        else:
            self.list.items.touch(i, self.store.item(i))
        self.app.badge()

    def primary(self, it):
        s = it["status"]
        if s in ("activa", "espera"):
            self.m.pause(it["id"])
        elif s == "lista":
            self.app.play(it["file"])
        else:
            self.m.resume(it["id"])

    def to_studio(self, its):
        files = [i["file"] for i in its if i["status"] == "lista"]
        if files:
            self.app.pages["estudio"].add(files)
            self.app.goto("estudio")

    def menu(self, it, pos):
        m, done = QMenu(self), it["status"] == "lista"
        m.addAction(PRIMARY[it["status"]][1], lambda: self.primary(it))
        if done:
            m.addAction(tr('Abrir con el programa habitual'), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(it["file"])))
            m.addAction(tr('Convertir o recortar'), lambda: self.to_studio([it]))
            m.addAction(tr('Mostrar en la carpeta'), lambda: reveal(it["file"]))
        m.addSeparator()
        m.addAction(tr('Copiar enlace'), lambda: self.app.copy(it["url"]))
        m.addAction(tr('Descargar en otro formato'), lambda: self.open_url(it["url"], False))
        m.addSeparator()
        m.addAction(tr('Quitar de la lista') if done else tr('Cancelar y quitar'), lambda: self.m.remove(it["id"]))
        if done:
            m.addAction(tr('Mover a la papelera'), lambda: self.trash([it]))
        m.exec(pos)

    def tools_menu(self):
        m = QMenu(self)
        m.addAction(tr('Pausar todo'), self.m.pause_all)
        m.addAction(tr('Reanudar todo'), self.m.resume_all)
        m.addSeparator()
        m.addAction(tr('Seleccionar todas'), self.pick_all)
        m.addAction(tr('Abrir la carpeta de descargas'), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.s["quick_folder"] or self.s["folder"])))
        m.addAction(tr('Quitar las completadas de la lista'), self.clear_done)
        m.exec(self.tools.mapToGlobal(self.tools.rect().bottomLeft()))

    def clear_done(self):
        n = self.store.q("select count(*) n from items where status='lista'")[0]["n"]
        if n and self.app.ask(trf('¿Quitar de la lista {0} descargas completadas? Los archivos se quedan en el disco.', n)):
            self.store.run("delete from items where status='lista'")
            self.m.listed.emit()

    # ----- selección
    def chosen(self):
        return [r for r in self.list.items.rows if r["id"] in self.list.items.checked]

    def files(self):
        return [r["file"] for r in self.chosen() if r["status"] == "lista"]

    def picked_changed(self):
        n = len(self.list.items.checked)
        self.picked.setVisible(n > 0)
        self.picked_n.setText(trf('{0} seleccionada', n) if n == 1 else trf('{0} seleccionadas', n))
        self.list.viewport().update()

    def pick_all(self):
        self.list.items.checked = set(self.list.items.pos)
        self.picked_changed()

    def unpick(self):
        self.list.items.checked.clear()
        self.picked_changed()

    def remove_picked(self):
        its = self.chosen()
        if self.app.ask(trf('¿Quitar {0} de la lista? Los archivos terminados se quedan en el disco.', len(its))):
            self.m.remove_many([i["id"] for i in its])

    def trash(self, its):
        its = [i for i in its if i["status"] == "lista"]
        if not its or not self.app.ask(trf('¿Mover {0} archivo(s) a la papelera?', len(its))):
            return
        for i in its:
            if Path(i["file"]).exists() and not QFile.moveToTrash(i["file"]):
                self.app.toast(tr('No se pudo mover a la papelera'), i["title"])
                continue
            self.store.run("delete from items where id=?", i["id"])
        self.m.listed.emit()

    # ----- resultados de una lista o búsqueda
    def _results(self):
        f, v = card()
        self.back = button(" " + tr('Volver'), self.clear)
        self.list_name = label("", "h2")
        self.list_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.filter = QLineEdit(placeholderText=tr('Filtrar por título'))
        self.filter.setMaximumWidth(220)
        self.filter.textChanged.connect(self.apply_filter)
        self.get = button(tr('Descargar'), self.get_many, True)
        h = row(self.back, self.list_name, self.filter, button(tr('Marcar todo'), lambda: self.check(True)), button(tr('Desmarcar'), lambda: self.check(False)), self.get)
        h.setStretch(1, 1)
        v.addLayout(h)
        self.tree = tree([tr('Título'), tr('Canal'), tr('Duración')], [200, 90])
        self.tree.setIconSize(QSize(96, 54))
        self.tree.itemChanged.connect(self.recount)
        self.tree.itemDoubleClicked.connect(lambda it, _c: it.setCheckState(0, Qt.Unchecked if it.checkState(0) == Qt.Checked else Qt.Checked))
        self.tree.verticalScrollBar().valueChanged.connect(lambda *_: self.load_icons())
        v.addWidget(self.tree, 1)
        return f

    def show_many(self, title, es, checked):
        self.entries, self.list_title = es, title
        self.list_name.setText(title or tr('Resultados de la búsqueda'))
        self.tree.blockSignals(True)
        self.tree.clear()
        blank = QPixmap(96, 54)
        blank.fill(QColor(self.app.colors()["line"]))
        for e in es:
            it = QTreeWidgetItem([e["title"], e["channel"], fmt_time(e["duration"])])
            it.setIcon(0, QIcon(blank))
            it.setToolTip(0, e["title"])
            it.setCheckState(0, Qt.Checked if checked else Qt.Unchecked)
            self.tree.addTopLevelItem(it)
        self.tree.blockSignals(False)
        self.filter.clear()
        self.stack.setCurrentIndex(1)
        self.recount()
        QTimer.singleShot(0, self.load_icons)

    def rows(self):
        return [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]

    def load_icons(self):
        """Solo pide las miniaturas que se ven."""
        area = self.tree.viewport().rect()
        self.tree.blockSignals(True)
        for e, r in zip(self.entries, self.rows()):
            if not e.get("shown") and not r.isHidden() and self.tree.visualItemRect(r).intersects(area):
                p = self.app.thumbs.get(e["thumb"])
                if p:
                    e["shown"] = True
                    r.setIcon(0, QIcon(cover(p, 96, 54, self.devicePixelRatioF())))
        self.tree.blockSignals(False)

    def thumb_ready(self, url):
        if self.one and self.one["thumb"] == url:
            self.set_pic()
        if self.stack.currentIndex() == 1:
            self.load_icons()

    def apply_filter(self, t):
        for r in self.rows():
            r.setHidden(t.lower() not in r.text(0).lower())
        self.load_icons()

    def check(self, on):
        self.tree.blockSignals(True)
        for r in self.rows():
            if not r.isHidden():
                r.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self.recount()

    def recount(self, *_):
        n = sum(r.checkState(0) == Qt.Checked for r in self.rows())
        self.get.setText(trf('Descargar {0}', n) if n else tr('Descargar'))
        self.get.setEnabled(n > 0)

    def get_many(self):
        self.download([e for e, r in zip(self.entries, self.rows()) if r.checkState(0) == Qt.Checked], self.list_title)
