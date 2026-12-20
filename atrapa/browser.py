"""Navegador integrado: bloqueo de anuncios y ventanas, detección de vídeos, HTTPS, historial y marcadores."""
import re
from . import extra
from .popup import site_of
from .widgets import *

ENGINES = {"duckduckgo": "https://duckduckgo.com/?q=", "google": "https://www.google.com/search?q=",
           "bing": "https://www.bing.com/search?q=", "brave": "https://search.brave.com/search?q="}
ADS = set("""doubleclick.net googlesyndication.com googleadservices.com adservice.google.com 2mdn.net adnxs.com amazon-adsystem.com taboola.com
outbrain.com criteo.com criteo.net pubmatic.com rubiconproject.com openx.net casalemedia.com smartadserver.com teads.tv adform.net mgid.com
revcontent.com popads.net popcash.net propellerads.com propellerclick.com onclickads.net adsterra.com hilltopads.net exoclick.com exosrv.com
juicyads.com trafficjunky.net adcolony.com 3lift.com sharethrough.com bidswitch.net yieldmo.com zedo.com serving-sys.com moatads.com
adroll.com media.net adblade.com adcash.com clickadu.com admaven.com onclkds.com highperformanceformat.com a-ads.com contextweb.com
indexww.com lijit.com sovrn.com spotxchange.com gumgum.com undertone.com advertising.com adsrvr.org yieldlab.net seedtag.com""".split())
HIDE = ("ins.adsbygoogle,[id^='google_ads_'],[id^='div-gpt-ad'],[id^='taboola-'],.taboola,.OUTBRAIN,[data-ad-slot],"
        "iframe[src*='doubleclick.net'],iframe[src*='googlesyndication.com']{display:none!important}")
MEDIA = re.compile(r"\.(m3u8|mpd|mp4|webm|m4v|mov|mkv|mp3|m4a|ogg|opus|flac|wav)$", re.I)


def base(host):
    p = host.lower().strip(".").split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-2]) <= 3 and len(p[-1]) == 2 else p[-2:])


def is_ad(host):
    p = host.lower().split(".")
    return any(".".join(p[i:]) in ADS for i in range(len(p) - 1))


def local(host):
    return host == "localhost" or ":" in host or bool(re.fullmatch(r"[\d.]+", host)) or "." not in host


class Browser(Page):
    def __init__(self, app):
        super().__init__(app, None, None)
        self.v.setContentsMargins(12, 12, 12, 12)
        self.view, self.found, self.blocked, self.plain, self.upgraded, self.offer = None, {}, 0, set(), "", None

    def ready(self):
        """Recién descargado: se quita el aviso y se abre el navegador."""
        while self.v.count():
            w = self.v.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.offer = None
        self.shown()
        if not self.view and not self.v.count():
            self.v.addWidget(label(tr('Navegador listo. Cierra y vuelve a abrir Atrapa para usarlo.'), "dim", True))

    def shown(self):
        if self.view:
            return
        try:
            from PySide6.QtWebEngineCore import (QWebEngineNewWindowRequest, QWebEnginePage, QWebEngineProfile, QWebEngineScript,
                                                 QWebEngineUrlRequestInfo, QWebEngineUrlRequestInterceptor)
            from PySide6.QtWebEngineWidgets import QWebEngineView
        except ImportError as e:
            if not self.v.count():
                if extra.installed():
                    self.v.addWidget(label(trf('No se pudo abrir el navegador: {0}', e), "bad", True))
                else:       # desde la 2.7 se descarga aparte, la primera vez que hace falta
                    self.offer = extra.Offer(self)
                    self.v.addWidget(self.offer)
            return
        page, Info, New = self, QWebEngineUrlRequestInfo, QWebEngineNewWindowRequest

        class Filter(QWebEngineUrlRequestInterceptor):
            def interceptRequest(self, i):
                kind = i.resourceType()
                page.request(i, kind == Info.ResourceType.ResourceTypeMainFrame, kind == Info.ResourceType.ResourceTypeMedia)

        self.profile = QWebEngineProfile("atrapa", self)
        self.profile.setPersistentStoragePath(str(core.DATA / "navegador"))
        self.profile.setCachePath(str(core.DATA / "navegador-cache"))
        self.sieve = Filter(self)
        self.profile.setUrlRequestInterceptor(self.sieve)
        self.saver = QTimer(self, singleShot=True, interval=800, timeout=self.save_cookies)
        self.cookies = {}
        cs = self.profile.cookieStore()
        cs.cookieAdded.connect(lambda c: (self.cookies.__setitem__(self.key(c), c), self.saver.start()))
        cs.cookieRemoved.connect(lambda c: (self.cookies.pop(self.key(c), None), self.saver.start()))
        cs.loadAllCookies()
        self.script = QWebEngineScript()
        self.script.setName("ocultar")
        self.script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        self.script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld)
        self.script.setRunsOnSubFrames(True)
        self.script.setSourceCode(f"(()=>{{const s=document.createElement('style');s.textContent={json.dumps(HIDE)};"
                                  "(document.head||document.documentElement).append(s)})()")
        self.view = QWebEngineView()
        self.web = QWebEnginePage(self.profile, self.view)
        self.web.newWindowRequested.connect(lambda r: self.window(r.requestedUrl(), r.isUserInitiated(), r.destination() in
                                            (New.DestinationType.InNewWindow, New.DestinationType.InNewDialog)))
        self.view.setPage(self.web)
        self.addr = QLineEdit(placeholderText=tr('Escribe una dirección o busca'))
        self.addr.returnPressed.connect(self.nav)
        self.view.urlChanged.connect(self.moved)
        self.view.titleChanged.connect(self.remember)
        self.view.loadFinished.connect(self.loaded)
        c = self.app.colors()
        self.star, self.books = QPushButton(), QPushButton()
        for b, ic, tip, f in ((self.star, "estrella", tr('Guardar en marcadores'), self.mark), (self.books, "mas", tr('Marcadores e historial'), self.menu)):
            b.setIcon(style.icon(ic, c["dim"], c["accent"]))
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.setFixedWidth(40)
            b.setStyleSheet("padding: 7px 0;")
            b.clicked.connect(lambda *_, f=f: f())
        self.star.setCheckable(True)
        self.seen = button("", self.pick, tip=tr('Vídeos y audios encontrados en esta página'))
        self.seen.hide()
        self.v.addLayout(row(button(tr('Atrás'), self.view.back), button(tr('Adelante'), self.view.forward), button(tr('Recargar'), self.view.reload),
                             self.addr, self.star, self.books, self.seen, button(tr('Descargar esta página'), self.grab, True)))
        self.bar = QFrame(objectName="notice")
        self.bar_text, self.bar_go = label("", None, True), button("", lambda: None)
        h = row(self.bar_text, self.bar_go, button(tr('Cerrar'), self.bar.hide), margins=(12, 6, 8, 6))
        h.setStretch(0, 1)
        self.bar.setLayout(h)
        self.bar.hide()
        self.v.addWidget(self.bar)
        self.v.addWidget(self.view, 1)
        self.view.setUrl(QUrl("https://www.youtube.com"))

    # ----- lo que pide la página
    def request(self, i, main, media):
        u, s = i.requestUrl(), self.s
        if main:
            host = u.host()
            if s["https"] and u.scheme() == "http" and not local(host) and host not in self.plain:
                self.upgraded = u.toString()
                safe = QUrl(u)
                safe.setScheme("https")
                if safe.port() == 80:
                    safe.setPort(-1)
                i.redirect(safe)
            return
        if s["adblock"] and is_ad(u.host()):
            i.block(True)
            self.blocked += 1
        elif s["detect"] and u.scheme() in ("http", "https") and (media or MEDIA.search(u.path())):
            QTimer.singleShot(0, lambda: self.detect(u))

    def detect(self, u):
        # En los sitios conocidos vale la propia página: sus trozos sueltos no sirven.
        if site_of(self.view.url().toString()) or re.search(r"googlevideo\.com$|fbcdn\.net$|cdninstagram\.com$|tiktokcdn", u.host()):
            return
        key = u.host() + u.path()
        if key not in self.found and len(self.found) < 30:
            self.found[key] = u.toString()
            self.count()

    def count(self):
        n = len(self.found) + bool(self.s["detect"] and site_of(self.view.url().toString()))
        self.seen.setText(tr('Vídeo detectado') if n == 1 else trf('{0} vídeos detectados', n))
        self.seen.setVisible(n > 0)

    def pick(self):
        if not self.found:
            return self.grab()
        m = QMenu(self)
        page, title = self.view.url().toString(), self.view.title()
        for k, u in self.found.items():
            m.addAction(k if len(k) < 70 else k[:30] + "…" + k[-38:], lambda u=u: self.take(u, title, page))
        m.exec(self.seen.mapToGlobal(self.seen.rect().bottomLeft()))

    def take(self, url, title, page):
        o = dict(self.app.pages["inicio"].options(), referer=page)
        if self.app.enqueue([dict(url=url, title=title or url)], o):
            self.app.goto("inicio")

    def window(self, u, user, separate):
        """Pestañas abiertas por ti, siempre; ventanas que saltan solas o van a otro sitio, no."""
        if not core.is_url(u.toString()):
            return
        other = base(u.host()) != base(self.view.url().host())
        if self.s["popblock"] and (not user or separate and other):
            return self.notice(trf('Ventana emergente bloqueada: {0}', u.host()), tr('Abrir'), lambda: self.view.setUrl(u))
        self.view.setUrl(u)

    def notice(self, text, action, slot):
        self.bar_text.setText(text)
        self.bar_go.setText(action)
        self.bar_go.clicked.disconnect()
        self.bar_go.clicked.connect(lambda *_: (self.bar.hide(), slot()))
        self.bar.show()

    def moved(self, u):
        self.addr.setText(u.toString())
        self.found.clear()
        self.count()
        self.star.setChecked(bool(self.store.q("select 1 from marks where url=?", u.toString())))
        have = self.web.scripts().find("ocultar")
        if self.s["adblock"] and not have:
            self.web.scripts().insert(self.script)
        elif not self.s["adblock"]:
            for x in have:
                self.web.scripts().remove(x)

    def loaded(self, ok):
        if not ok and self.upgraded:
            u, self.upgraded = QUrl(self.upgraded), ""
            if u.host() == self.view.url().host() or not self.view.url().host():
                self.notice(trf('{0} no funciona con conexión cifrada.', u.host()), tr('Abrir sin cifrar'), lambda: (self.plain.add(u.host()), self.view.setUrl(u)))
        elif ok:
            self.upgraded = ""

    # ----- historial y marcadores
    def remember(self, title):
        u = self.view.url().toString()
        if core.is_url(u):
            self.store.run("insert or replace into history values(?,?,?)", u, title or u, time.time())
            self.store.run("delete from history where url not in (select url from history order by seen desc limit 1000)")

    def mark(self):
        u = self.view.url().toString()
        if self.star.isChecked() and core.is_url(u):
            self.store.run("insert or replace into marks values(?,?,?)", u, self.view.title() or u, time.time())
        else:
            self.star.setChecked(False)
            self.store.run("delete from marks where url=?", u)

    def menu(self):
        m = QMenu(self)
        for head, sql in ((tr('Marcadores'), "select * from marks order by title collate nocase limit 25"), (tr('Historial reciente'), "select * from history order by seen desc limit 15")):
            m.addSection(head)
            m.addAction(head).setEnabled(False)
            items = self.store.q(sql)
            for i in items:
                m.addAction(i["title"][:60].replace("&", "&&"), lambda u=i["url"]: self.view.setUrl(QUrl(u)))
            if not items:
                m.addAction(tr('Vacío')).setEnabled(False)
        m.exec(self.books.mapToGlobal(self.books.rect().bottomLeft()))

    def nav(self):
        t = self.addr.text().strip()
        if not core.is_url(t):
            t = "https://" + t if "." in t and " " not in t else ENGINES[self.s["engine"]] + bytes(QUrl.toPercentEncoding(t)).decode()
        self.view.setUrl(QUrl(t))

    def grab(self):
        u = self.view.url().toString()
        if core.is_url(u):
            self.app.goto("inicio")
            self.app.pages["inicio"].open_url(u, False)

    # ----- sesión
    @staticmethod
    def key(c):
        return c.domain(), c.path(), bytes(c.name())

    def forget(self):
        core.COOKIES.unlink(missing_ok=True)
        if not self.view:
            self.shown()
        if self.view:
            self.cookies.clear()
            self.profile.cookieStore().deleteAllCookies()
            self.profile.clearHttpCache()
            self.view.reload()

    def save_cookies(self):
        """Solo se escribe si el usuario eligió usar esta sesión en Ajustes."""
        if self.s["cookies"] != "atrapa":
            return
        out = ["# Netscape HTTP Cookie File"]
        for c in self.cookies.values():
            d, e = c.domain(), c.expirationDate()
            name, val = bytes(c.name()).decode("latin1"), bytes(c.value()).decode("latin1")
            out.append("\t".join([("#HttpOnly_" if c.isHttpOnly() else "") + d, "TRUE" if d.startswith(".") else "FALSE", c.path(),
                                  "TRUE" if c.isSecure() else "FALSE", str(e.toSecsSinceEpoch() if e.isValid() else 0), name, val]))
        core.COOKIES.write_text("\n".join(out) + "\n", "utf-8")
