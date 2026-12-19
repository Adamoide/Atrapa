"""Ajustes por secciones, con buscador, y despedida al desinstalar."""
import platform
from PySide6.QtCore import QSettings, QTime
from .widgets import *

SECTIONS = [("General", "ajustes"), ("Descargas", "bajar"), ("Archivos y carpetas", "carpeta"), ("Reproductor", "play"),
            ("Navegador", "navegador"), ("Avanzado", "wifi"), ("Acerca de", "info")]
COUNTRIES = [("Automático", ""), ("España", "ES"), ("Estados Unidos", "US"), ("Reino Unido", "GB"), ("Francia", "FR"), ("Alemania", "DE"),
             ("Italia", "IT"), ("Portugal", "PT"), ("México", "MX"), ("Argentina", "AR"), ("Colombia", "CO"), ("Japón", "JP")]


# ---------- Desinstalar ----------
class Goodbye(QDialog):
    """Pregunta el motivo y lo manda al creador solo si la persona pulsa Enviar."""
    REASONS = ["No me funciona", "Me resulta difícil de usar", "Le falta algo que necesito", "Ya no lo necesito", "Otro motivo"]

    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle("Desinstalar Atrapa")
        self.setMinimumWidth(540)
        self.net, self.rep = QNetworkAccessManager(self), None
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        v.addWidget(label("Sentimos que te vayas" if core.BUZON else "¿Desinstalar Atrapa?", "h1"))
        self.send = None
        if core.BUZON:
            v.addWidget(label("¿Cuál es el motivo? Tu respuesta nos ayuda a seguir mejorando el programa.", None, True))
            self.reason = combo([("Elige un motivo", "")] + [(r, r) for r in self.REASONS])
            self.text = QPlainTextEdit(placeholderText="Cuéntanos qué ha pasado o qué mejorarías (opcional)")
            self.text.setFixedHeight(110)
            self.text.setTabChangesFocus(True)
            v.addWidget(self.reason)
            v.addWidget(self.text)
            v.addWidget(label("Al enviar, el creador de Atrapa recibe el motivo, lo que escribas y la versión del programa, a través del servicio "
                              "Formspree. No se envían tus descargas. No escribas contraseñas ni datos privados.", "dim", True))
            self.send = button("Enviar y desinstalar", self.submit, True)
            self.reason.currentIndexChanged.connect(self.sync)
            self.text.textChanged.connect(self.sync)
            self.sync()
        else:
            v.addWidget(label("Los vídeos y la música que has descargado no se borran.", "dim", True))
        self.msg = label("", "bad", True)
        self.msg.hide()
        v.addWidget(self.msg)
        self.skip = button("Desinstalar sin enviar" if core.BUZON else "Desinstalar", self.accept)
        v.addLayout(row(None, button("Cancelar", self.reject), self.skip, *([self.send] if self.send else [])))

    def sync(self, *_):
        self.send.setEnabled(not self.rep and bool(self.reason.currentData() or self.text.toPlainText().strip()))

    def submit(self):
        rq = QNetworkRequest(QUrl("https://formspree.io/f/" + core.BUZON))
        rq.setHeader(QNetworkRequest.ContentTypeHeader, "application/json")
        rq.setRawHeader(b"Accept", b"application/json")
        rq.setTransferTimeout(15000)
        body = {"_subject": "Atrapa: motivo de desinstalación", "motivo": self.reason.currentData() or "Sin elegir",
                "mensaje": self.text.toPlainText().strip()[:3000], "version": core.VERSION}
        self.msg.hide()
        self.rep = self.net.post(rq, json.dumps(body, ensure_ascii=False).encode())
        self.send.setText("Enviando…")
        self.sync()
        self.rep.finished.connect(self.sent)

    def sent(self):
        ok = self.rep.error() == QNetworkReply.NoError
        self.rep.deleteLater()
        self.rep = None
        if ok:
            return self.accept()
        self.send.setText("Reintentar")
        self.msg.setText("No se ha podido enviar. Puedes reintentarlo o desinstalar sin enviar.")
        self.msg.show()
        self.sync()


class Proxies(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.setWindowTitle("Rotación de proxy")
        self.resize(520, 340)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 20, 22, 18)
        v.addWidget(label("Un proxy por línea", "h2"))
        v.addWidget(label("Cada descarga usará el siguiente de la lista. Si está vacía, se usa el proxy normal.", "dim", True))
        self.box = QPlainTextEdit("\n".join(page.s["proxies"]), placeholderText="http://servidor:puerto\nsocks5://servidor:puerto")
        v.addWidget(self.box, 1)
        self.msg = label("", "bad", True)
        v.addWidget(self.msg)
        v.addLayout(row(None, button("Cancelar", self.reject), button("Guardar", self.save, True)))

    def save(self):
        self.value = [x.strip() for x in self.box.toPlainText().splitlines() if x.strip()]
        bad = [x for x in self.value if not valid_proxy(x)]
        if bad:
            return self.msg.setText(f"Esta línea no es válida: {bad[0]}")
        self.accept()


def valid_proxy(t):
    u = QUrl(t)
    return u.scheme() in ("http", "https", "socks4", "socks5", "socks5h") and bool(u.host()) and " " not in t


class Line(QWidget):
    """Una opción: icono, título, explicación y el control a la derecha (o debajo si es ancho)."""
    def __init__(self, icon_name, title, desc, control=None, below=None):
        super().__init__()
        self.icon_name, self.find = icon_name, f"{title} {desc}".lower()
        self.pic = QLabel()
        self.pic.setFixedSize(24, 24)
        self.title, self.desc = label(title, "h3", True), label(desc, "dim", True)
        if not desc:             # nunca setVisible(True) aquí: aún no tiene padre y saldría como ventana suelta
            self.desc.hide()
        t = QVBoxLayout()
        t.setSpacing(2)
        t.addWidget(self.title)
        t.addWidget(self.desc)
        h = row(self.pic, t, *([control] if control else []))
        h.setStretch(1, 1)
        h.setSpacing(14)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 7, 0, 7)
        v.setSpacing(8)
        v.addLayout(h)
        if below:
            v.addWidget(below)

    def say(self, text):
        self.desc.setText(text)
        self.desc.setVisible(bool(text))


class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app, None, None)
        self.v.setContentsMargins(20, 20, 20, 16)
        self.lines, self.cards, self.current = [], [], "General"
        side = QWidget()
        side.setFixedWidth(228)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 0, 8, 0)
        sv.setSpacing(4)
        sv.addWidget(label("Ajustes", "h1"))
        self.find = QLineEdit(placeholderText="Buscar un ajuste", clearButtonEnabled=True)
        self.find.textChanged.connect(self.filter)
        sv.addWidget(self.find)
        sv.addSpacing(8)
        self.navs, group = {}, QButtonGroup(self)
        for n, ic in SECTIONS:
            b = QPushButton("  " + n, objectName="setnav", checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda *_, n=n: self.open(n))
            group.addButton(b)
            self.navs[n] = b, ic
            sv.addWidget(b)
        sv.addStretch()
        self.area = QScrollArea(widgetResizable=True)
        inner = QWidget(objectName="scroll")
        self.col = QVBoxLayout(inner)
        self.col.setContentsMargins(4, 0, 10, 0)
        self.col.setSpacing(12)
        self.area.setWidget(inner)
        h = row(side, self.area)
        h.setStretch(1, 1)
        self.v.addLayout(h, 1)
        self.empty = label("Ningún ajuste coincide con la búsqueda.", "dim")
        self.col.addWidget(self.empty)
        self.build()
        self.col.addStretch()
        self.open("General")

    # ----- piezas
    def card(self, section, title=""):
        f, v = card()
        v.setSpacing(2)
        if title:
            v.addWidget(label(title, "h2"))
        f.section, f.lines, f.name = section, [], title.lower()
        self.cards.append(f)
        self.col.addWidget(f)
        return f

    def add(self, c, *a, **k):
        l = Line(*a, **k)
        c.layout().addWidget(l)
        c.lines.append(l)
        self.lines.append(l)
        return l

    def switch(self, c, key, ic, title, desc="", after=None):
        w = Switch(self.app, self.s[key])
        w.setAccessibleName(title)
        w.toggled.connect(lambda on: (self.s.put(key, on), after and after()))
        self.add(c, ic, title, desc, w)
        return w

    def spin(self, key, suffix="", special="", step=1, after=None):
        lo, hi = core.LIMITS[key]
        w = QSpinBox(minimum=lo, maximum=hi, suffix=suffix, specialValueText=special, singleStep=step, value=self.s[key])
        w.setFixedWidth(150)
        w.setFocusPolicy(Qt.StrongFocus)
        w.wheelEvent = lambda e: e.ignore()
        w.valueChanged.connect(lambda x: (self.s.put(key, x), after and after()))
        return w

    def choose(self, key, opts, after=None):
        w = combo(opts, self.s[key])
        w.setMinimumWidth(200)
        w.setFocusPolicy(Qt.StrongFocus)
        w.wheelEvent = lambda e: e.ignore()
        w.currentIndexChanged.connect(lambda *_: (self.s.put(key, w.currentData()), after and after()))
        return w

    def slider(self, c, key, ic, title, desc, show, hi=None):
        lo, top = core.LIMITS[key]
        w, val = QSlider(Qt.Horizontal, minimum=lo, maximum=hi or top, value=self.s[key]), label(show(self.s[key]), "h3")
        w.setAccessibleName(title)
        w.wheelEvent = lambda e: e.ignore()
        w.valueChanged.connect(lambda x: (val.setText(show(x)), self.s.put(key, x)))
        self.add(c, ic, title, desc, val, below=w)

    def danger(self, text, slot):
        b = button(text, slot)
        b.setObjectName("danger")
        return b

    # ----- secciones
    def build(self):
        s, app = self.s, self.app
        home = lambda: app.pages["inicio"]
        # General
        c = self.card("General")
        self.switch(c, "notify", "siguiendo", "Notificaciones", "Avisar cuando terminen las descargas")
        if core.WIN:
            self.boot = Switch(app, bool(self.run_key().value("Atrapa")))
            self.boot.toggled.connect(self.set_boot)
            self.add(c, "encender", "Iniciar Atrapa con Windows", "Se abre oculto junto al reloj, listo para detectar enlaces", self.boot)
        self.switch(c, "tray", "bajar", "Seguir junto al reloj al cerrar la ventana")
        c = self.card("General", "Aspecto")
        self.theme = self.choose("tema", [("Oscuro", "oscuro"), ("Claro", "claro")], app.apply_theme)
        self.add(c, "luna", "Tema", "", self.theme)
        self.add(c, "color", "Color principal", "", self.choose("accent", [(n, k) for k, (n, *_r) in style.ACCENTS.items()], app.apply_theme))
        c = self.card("General", "Aviso al copiar un enlace")
        self.clip = self.switch(c, "clipboard", "copiados", "Descarga rápida", "Mostrar un aviso abajo a la derecha al copiar el enlace de un vídeo", self.state)
        self.clip_state = self.add(c, "radar", "Estado", "", button("Reactivar", self.wake))
        c = self.card("General", "Uso y errores")
        c.layout().addWidget(label("Se quedan en este equipo. Atrapa no los envía a nadie.", "dim", True))
        self.stats = self.add(c, "grafica", "Estadísticas", "")
        self.add(c, "info", "Informe de errores", "Guarda un archivo de texto con los últimos fallos, por si quieres enviárselo al desarrollador", button("Guardar", self.report))

        # Descargas
        c = self.card("Descargas")
        self.concurrent = self.spin("concurrent", after=lambda: home().many.setValue(s["concurrent"]))
        self.add(c, "descargas", "Descargas simultáneas", "Cuántas se descargan al mismo tiempo", self.concurrent)
        self.auto = self.switch(c, "auto", "play", "Iniciar descargas automáticamente", "Al pegar el enlace de un vídeo en Inicio, empezar sin preguntar",
                                lambda: home().auto.setChecked(s["auto"]))
        self.switch(c, "near_quality", "opciones", "Calidad alternativa al descargar varios", "Si un vídeo no está en la calidad elegida, usar la más cercana. Apagado, ese vídeo se omite")
        self.switch(c, "force_mp4", "girar", "Guardar siempre en MP4", "Pasa a MP4 todos los vídeos, aunque elijas otro formato")
        self.switch(c, "h264", "video", "Preferir H.264 en MP4", "Es el que funciona en más aparatos. En 4K se usan otros")
        self.slider(c, "limit_kb", "rapido", "Límite general de velocidad", "Se reparte entre las descargas simultáneas",
                    lambda x: "Sin límite" if not x else fmt_size(x * 1024) + "/s", 50000)
        c = self.card("Descargas", "Contenido del archivo")
        self.add(c, "texto", "Idiomas de subtítulos", "Códigos separados por comas", self.text("sub_langs", "es,en"))
        self.switch(c, "sub_auto", "texto", "Subtítulos automáticos", "Usarlos si no hay otros")
        self.switch(c, "embed_meta", "info", "Guardar título, autor y capítulos")
        self.switch(c, "embed_thumb", "video", "Poner la miniatura como carátula")
        self.add(c, "estudio", "Patrocinios en YouTube", "Tramos marcados por la comunidad de SponsorBlock",
                 self.choose("sponsorblock", [("Dejarlos", "no"), ("Marcarlos", "marcar"), ("Quitarlos", "quitar")]))
        c = self.card("Descargas", "Canales que sigues")
        self.add(c, "siguiendo", "Buscar vídeos nuevos cada", "", self.spin("follow_hours", " h"))

        # Archivos
        c = self.card("Archivos y carpetas")
        self.folder = self.add(c, "carpeta", "Carpeta de descargas", s["folder"], button("Cambiar", self.pick))
        self.switch(c, "subfolders", "carpeta", "Separar vídeo y audio", "Guardar cada tipo en su carpeta")
        self.add(c, "texto", "Nombre de los archivos", "", self.choose("template", core.TEMPLATES))
        c = self.card("Archivos y carpetas", "Limpieza")
        self.rest = self.add(c, "borrar", "Restos de descargas", "Trozos de descargas que ya no están en la lista", button("Buscar", self.clean))
        self.cache = self.add(c, "disco", "Enlaces ya leídos", "", button("Vaciar", self.clear_cache))
        self.pics = self.add(c, "video", "Miniaturas guardadas", "", button("Vaciar", self.clear_pics))
        c = self.card("Archivos y carpetas", "Copia de seguridad")
        self.add(c, "subir", "Exportar configuración", "", button("Exportar", self.export))
        self.add(c, "bajar", "Importar configuración", "", button("Importar", self.load))
        self.add(c, "repetir", "Restablecer valores predeterminados", "Tus descargas no se tocan", self.danger("Restablecer", self.reset))

        # Reproductor
        c = self.card("Reproductor")
        self.switch(c, "hw", "rayo", "Decodificación por hardware", "Usar la tarjeta gráfica si se puede. Apágalo si ves la imagen verde o a tirones. Se aplica al volver a abrir Atrapa")
        self.switch(c, "bg_audio", "cascos", "Audio en segundo plano", "Seguir sonando al cambiar de ventana. Se aplica al próximo vídeo que abras")

        # Navegador
        c = self.card("Navegador")
        self.add(c, "buscar", "Buscador", "", self.choose("engine", [("DuckDuckGo", "duckduckgo"), ("Google", "google"), ("Bing", "bing"), ("Brave", "brave")]))
        c = self.card("Navegador", "Contenido de la página")
        self.switch(c, "adblock", "prohibido", "Bloquear anuncios", "Bloquea las redes de publicidad más conocidas. No quita los anuncios dentro de los vídeos de YouTube")
        self.switch(c, "popblock", "ventana", "Bloquear ventanas emergentes", "Impide las que se abren solas o llevan a otro sitio")
        self.switch(c, "detect", "radar", "Detectar vídeos", "Encuentra los vídeos y audios que carga la página y los ofrece para descargar")
        c = self.card("Navegador", "Seguridad y privacidad")
        self.switch(c, "https", "candado", "Forzar HTTPS", "Abrir las páginas con conexión cifrada")
        self.add(c, "reloj", "Historial", "", self.danger("Borrar todo", lambda: self.wipe("history", "¿Borrar todo el historial del navegador de Atrapa?")))
        self.add(c, "estrella", "Marcadores", "", self.danger("Borrar todo", lambda: self.wipe("marks", "¿Borrar todos los marcadores del navegador de Atrapa?")))
        self.add(c, "galleta", "Sesiones y cookies", "Cierra la sesión en todos los sitios del navegador de Atrapa", self.danger("Borrar todo", self.wipe_cookies))

        # Avanzado
        c = self.card("Avanzado", "Red")
        self.net = self.switch(c, "mobile_block", "wifi", "Solo con wifi o cable", "Con datos móviles o una conexión de uso medido, las descargas esperan", lambda: self.app.m.set_mobile(self.app.m.mobile))
        self.switch(c, "adaptive", "partes", "Partes automáticas", "Divide cada descarga en más o menos partes según tu velocidad", self.sync_parts)
        self.frag = self.add(c, "partes", "Partes por descarga", "", self.spin("fragments"))
        self.switch(c, "quiet", "luna", "Horario tranquilo", "Descargar más despacio durante unas horas", self.sync_quiet)
        a, b = self.clock("quiet_from"), self.clock("quiet_to")
        box = QWidget()
        box.setLayout(row(label("De"), a, label("a"), b, self.spin("quiet_kb", " KB/s", step=50, after=self.app.m.pump)))
        self.hours = self.add(c, "reloj", "Horas y velocidad", "", box)
        c = self.card("Avanzado", "Proxy")
        self.add(c, "llave", "Proxy", "Déjalo vacío para no usar ninguno", self.text("proxy", "http://servidor:puerto", valid_proxy))
        self.rot = self.add(c, "girar", "Rotación de proxy", "", button("Editar", self.edit_proxies))
        c = self.card("Avanzado", "Restricciones por país")
        self.switch(c, "geo", "navegador", "Saltar el bloqueo geográfico", "Intenta que el sitio te vea en otro país. Solo funciona en algunos; para el resto hace falta un proxy", self.sync_geo)
        self.country = self.add(c, "navegador", "País", "", self.choose("geo_country", COUNTRIES))
        c = self.card("Avanzado", "Sesión del navegador")
        self.add(c, "galleta", "Usar mi sesión de", "Para vídeos a los que tu cuenta tiene acceso. Con Edge y Chrome suele fallar, porque Windows cifra su sesión",
                 self.choose("cookies", [("Ninguna", "no"), ("Navegador de Atrapa", "atrapa"), ("Firefox", "firefox"), ("Edge", "edge"), ("Chrome", "chrome")], self.cookie_mode))
        c = self.card("Avanzado", "Ajuste fino de la red")
        self.slider(c, "timeout", "reloj", "Tiempo de espera", "Cuánto esperar a que responda el sitio", lambda x: f"{x} s")
        self.slider(c, "retries", "repetir", "Reintentos máximos", "Veces que se repite una petición que falla", str)
        self.slider(c, "chunk_mb", "disco", "Tamaño de bloque", "Pide el archivo en bloques de este tamaño", lambda x: f"{x} MB" if x else "Automático")

        # Acerca de
        c = self.card("Acerca de")
        self.add(c, "info", "Atrapa", "Versión " + core.VERSION)
        self.news = self.add(c, "girar", "Actualizaciones", "", button("Buscar", lambda: app.updater.check(True)))
        self.switch(c, "updates", "siguiendo", "Buscar versiones nuevas", "Lo mira en GitHub al abrir Atrapa. Nunca instala nada sin que pulses Actualizar")
        self.add(c, "persona", "Desarrollador", core.DEVELOPER)
        self.add(c, "texto", "Licencias", "Componentes libres que usa el programa", button("Ver", self.licenses))
        c = self.card("Acerca de", "Motor de descargas")
        self.upd = button("Actualizar", self.update_engine)
        self.engine = self.add(c, "girar", "yt-dlp", "", self.upd)
        c.layout().addWidget(label("Los sitios cambian a menudo. Si algo deja de descargarse, actualízalo.", "dim", True))
        c = self.card("Acerca de", "Desinstalar")
        self.add(c, "borrar", "Quitar Atrapa de este equipo", "Tus vídeos y tu música se conservan", self.danger("Desinstalar", app.uninstall))
        self.sync_parts()
        self.sync_quiet()
        self.sync_geo()

    def text(self, key, hint, ok=None):
        w = QLineEdit(self.s[key], placeholderText=hint)
        w.setFixedWidth(260)

        def save():
            t = w.text().strip()
            if t and ok and not ok(t):
                w.setText(self.s[key])
                return QMessageBox.information(self, core.APP, "Ese valor no es válido. Ejemplo: " + hint)
            self.s.put(key, t or core.DEFAULTS[key])
        w.editingFinished.connect(save)
        return w

    def clock(self, key):
        w = QTimeEdit(QTime.fromString(self.s[key], "HH:mm"))
        w.setDisplayFormat("HH:mm")
        w.timeChanged.connect(lambda t: (self.s.put(key, t.toString("HH:mm")), self.app.m.pump()))
        return w

    # ----- navegación y búsqueda
    def open(self, name):
        self.current = name
        self.navs[name][0].setChecked(True)
        self.find.blockSignals(True)
        self.find.clear()
        self.find.blockSignals(False)
        self.filter("")
        self.area.verticalScrollBar().setValue(0)

    def filter(self, t):
        t, seen = t.strip().lower(), False
        for c in self.cards:
            hits = 0
            for l in c.lines:
                on = not getattr(l, "off", False) and (not t or t in l.find or t in c.name or t in c.section.lower())
                l.setVisible(on)
                hits += on
            show = hits > 0 if t else c.section == self.current
            c.setVisible(show)
            seen |= show
        self.empty.setVisible(not seen)

    def toggle(self, line, on):
        line.off = not on
        self.filter(self.find.text())

    def sync_parts(self):
        self.toggle(self.frag, not self.s["adaptive"])

    def sync_quiet(self):
        self.toggle(self.hours, self.s["quiet"])
        self.app.m.pump()

    def sync_geo(self):
        self.toggle(self.country, self.s["geo"])

    def shown(self):
        self.concurrent.setValue(self.s["concurrent"])
        self.auto.setChecked(self.s["auto"])
        self.state()
        self.sizes()
        self.numbers()
        n = len(self.s["proxies"])
        self.rot.say(f"{n} proxies" if n else "Sin proxies de rotación")
        if not self.engine.desc.text():
            self.version()

    def sync_theme(self):
        c = self.app.colors()
        self.theme.blockSignals(True)
        self.theme.setCurrentIndex(self.theme.findData(self.s["tema"]))
        self.theme.blockSignals(False)
        for l in self.lines:
            l.pic.setPixmap(style.icon(l.icon_name, c["dim"]).pixmap(22, 22))
        for b, ic in self.navs.values():
            b.setIcon(style.icon(ic, c["dim"], c["accent"]))

    # ----- acciones
    def state(self):
        left = int(self.app.quiet_until - time.time())
        on = self.s["clipboard"]
        self.clip_state.say("Desactivado" if not on else f"En silencio durante {left // 60 + 1} min" if left > 0 else "Activado. Aparece al copiar un enlace de vídeo")

    def wake(self):
        self.app.quiet_until, self.app.last_clip = 0, ("", 0)
        self.clip.setChecked(True)
        self.state()

    def numbers(self):
        q = self.store.q("select status, count(*) n, sum(size) b from items where status in ('lista','error') group by status")
        d = {x["status"]: x for x in q}
        sites = {}
        for i in self.store.q("select url from items where status='lista'"):
            h = QUrl(i["url"]).host().removeprefix("www.")
            sites[h] = sites.get(h, 0) + 1
        top = ", ".join(f"{h} ({n})" for h, n in sorted(sites.items(), key=lambda x: -x[1])[:3] if h)
        done = d.get("lista", dict(n=0, b=0))
        self.stats.say(f"{done['n']} completadas, {d.get('error', dict(n=0))['n']} con error, {fmt_size(done['b'])} en total" + (f". Más usados: {top}" if top else ""))

    def report(self):
        f = QFileDialog.getSaveFileName(self, "Guardar informe", str(Path.home() / "Informe de Atrapa.txt"), "Texto (*.txt)")[0]
        if f:
            Path(f).write_text(self.report_text(), "utf-8")
            reveal(f)

    def report_text(self):
        out = [f"Atrapa {core.VERSION}", platform.platform(), self.engine.desc.text(), "", "Últimas descargas con error:"]
        for i in self.store.q("select url, error, created from items where status='error' order by id desc limit 20"):
            out.append(f"- {time.strftime('%d/%m/%Y', time.localtime(i['created']))} {QUrl(i['url']).host()}: {i['error']}")
        log = core.DATA / "errores.log"
        if log.exists():
            out += ["", "Fallos del programa:", log.read_text("utf-8", "replace")[-20000:].replace(str(Path.home()), "~")]
        return "\n".join(out)

    def pick(self):
        d = QFileDialog.getExistingDirectory(self, "Carpeta de descargas", self.s["folder"])
        if d:
            self.s.put("folder", d)
            self.folder.say(d)
            self.app.pages["inicio"].folder_label()

    def clean(self):
        files = core.leftovers(self.store, self.s)
        if not files:
            return self.rest.say("No hay restos que limpiar")
        size = sum(f.stat().st_size for f in files)
        if self.app.ask(f"Hay {len(files)} archivos a medias ({fmt_size(size)}). ¿Moverlos a la papelera?"):
            n = sum(QFile.moveToTrash(str(f)) is not False for f in files)
            self.rest.say(f"{n} archivos movidos a la papelera")

    def sizes(self):
        for line, p in ((self.cache, core.CACHE), (self.pics, self.app.thumbs.dir)):
            n, b = core.folder_size(p)
            line.say(f"{n} {'elemento' if n == 1 else 'elementos'}, {fmt_size(b)}")

    @staticmethod
    def empty_dir(p):
        for f in p.glob("*") if p.exists() else ():
            f.unlink(missing_ok=True)

    def clear_cache(self):
        self.empty_dir(core.CACHE)
        self.sizes()

    def clear_pics(self):
        self.empty_dir(self.app.thumbs.dir)
        self.sizes()

    def export(self):
        f = QFileDialog.getSaveFileName(self, "Exportar configuración", str(Path.home() / "Atrapa ajustes.json"), "Ajustes (*.json)")[0]
        if f:
            # El proxy puede llevar contraseña: no sale en la copia.
            d = {k: v for k, v in self.s.items() if k not in ("proxy", "proxies", "speed_seen", "skip_version")}
            Path(f).write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
            reveal(f)

    def load(self):
        f = QFileDialog.getOpenFileName(self, "Importar configuración", str(Path.home()), "Ajustes (*.json)")[0]
        if f:
            try:
                d = core.clean(json.loads(Path(f).read_text("utf-8")))
            except (OSError, ValueError):
                d = {}
            if not d:
                return QMessageBox.information(self, core.APP, "Ese archivo no contiene ajustes de Atrapa.")
            self.renew(d)

    def reset(self):
        if self.app.ask("¿Volver a los ajustes de fábrica? Tus descargas y tus archivos no se tocan."):
            self.renew({"folder": self.s["folder"]})

    def renew(self, d):
        self.s.replace_all(d)
        if self.s["cookies"] != "atrapa":
            core.COOKIES.unlink(missing_ok=True)
        QTimer.singleShot(0, self.app.rebuild_settings)

    def wipe(self, table, text):
        if self.app.ask(text):
            self.store.run(f"delete from {table}")

    def wipe_cookies(self):
        if self.app.ask("¿Cerrar la sesión en todos los sitios del navegador de Atrapa?"):
            self.app.pages["navegador"].forget()

    def edit_proxies(self):
        d = Proxies(self)
        if d.exec():
            self.s.put("proxies", d.value)
            self.shown()

    def cookie_mode(self):
        if self.s["cookies"] == "atrapa":
            b = self.app.pages["navegador"]
            b.save_cookies() if b.view else self.app.goto("navegador")
        else:
            core.COOKIES.unlink(missing_ok=True)

    def licenses(self):
        p = core.ROOT / "licencias"
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p if p.exists() else core.ROOT)))

    @staticmethod
    def run_key():
        return QSettings(r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run", QSettings.NativeFormat)

    def set_boot(self, on):
        k = self.run_key()
        if on:
            k.setValue("Atrapa", f'"{Path(sys.executable).with_name("pythonw.exe")}" "{core.ROOT / "Atrapa.pyw"}" --bandeja')
        else:
            k.remove("Atrapa")

    def tell(self, text):
        # Esta página se rehace al importar ajustes: se escribe siempre en la que esté viva.
        self.app.pages["ajustes"].engine.say(text)

    def version(self):
        if getattr(self.app, "asking", False):
            return
        self.app.asking = True
        p = QProcess(self.app)

        def end(*_):
            self.app.asking = False
            self.tell("Versión " + bytes(p.readAllStandardOutput()).decode().strip())
            p.deleteLater()
        p.finished.connect(end)
        p.start(core.python_exe(), ["-m", "yt_dlp", "--ignore-config", "--version"])

    def update_engine(self):
        if self.app.m.live:
            return self.tell("Espera a que terminen las descargas o páusalas.")
        self.upd.setEnabled(False)
        self.tell("Actualizando…")
        self.up = QProcess(self.app)

        def end(code, *_):
            self.app.pages["ajustes"].upd.setEnabled(True)
            self.version() if code == 0 else self.tell("No se pudo actualizar. Revisa la conexión a Internet.")
        self.up.setProcessEnvironment(core.env())
        self.up.finished.connect(end)
        self.up.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and end(1))
        self.up.start(core.python_exe(), ["-m", "pip", "install", "--no-input", "--disable-pip-version-check", "-U", "yt-dlp[default]"])
