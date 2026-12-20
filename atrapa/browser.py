"""Navegador integrado: bloqueo de anuncios y ventanas, detección de vídeos, HTTPS, historial y marcadores.

Usa el motor de Edge que ya trae Windows (atrapa/webview.py), así que va siempre dentro de Atrapa sin ocupar casi nada.
"""
import html, re, shutil
from . import webview
from .popup import site_of
from .widgets import *

ENGINES = {"duckduckgo": "https://duckduckgo.com/?q=", "google": "https://www.google.com/search?q=",
           "bing": "https://www.bing.com/search?q=", "brave": "https://search.brave.com/search?q="}
ENGINE_NAMES = {"duckduckgo": "DuckDuckGo", "google": "Google", "bing": "Bing", "brave": "Brave"}
ADS = set("""doubleclick.net googlesyndication.com googleadservices.com adservice.google.com 2mdn.net adnxs.com amazon-adsystem.com taboola.com
outbrain.com criteo.com criteo.net pubmatic.com rubiconproject.com openx.net casalemedia.com smartadserver.com teads.tv adform.net mgid.com
revcontent.com popads.net popcash.net propellerads.com propellerclick.com onclickads.net adsterra.com hilltopads.net exoclick.com exosrv.com
juicyads.com trafficjunky.net adcolony.com 3lift.com sharethrough.com bidswitch.net yieldmo.com zedo.com serving-sys.com moatads.com
adroll.com media.net adblade.com adcash.com clickadu.com admaven.com onclkds.com highperformanceformat.com a-ads.com contextweb.com
indexww.com lijit.com sovrn.com spotxchange.com gumgum.com undertone.com advertising.com adsrvr.org yieldlab.net seedtag.com""".split())
HIDE = ("ins.adsbygoogle,[id^='google_ads_'],[id^='div-gpt-ad'],[id^='taboola-'],.taboola,.OUTBRAIN,[data-ad-slot],"
        "iframe[src*='doubleclick.net'],iframe[src*='googlesyndication.com']{display:none!important}")
HIDE_JS = ("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent=%s;"
           "(document.head||document.documentElement).append(s)})" % json.dumps(HIDE))
MEDIA = re.compile(r"\.(m3u8|mpd|mp4|webm|m4v|mov|mkv|mp3|m4a|ogg|opus|flac|wav)$", re.I)
# Accesos de la página de inicio: solo el nombre y una inicial, sin logos de otras marcas.
SITES = [("YouTube", "https://www.youtube.com"), ("TikTok", "https://www.tiktok.com"), ("Instagram", "https://www.instagram.com"),
         ("X", "https://x.com"), ("Twitch", "https://www.twitch.tv"), ("Facebook", "https://www.facebook.com"),
         ("Vimeo", "https://vimeo.com"), ("SoundCloud", "https://soundcloud.com"), ("Dailymotion", "https://www.dailymotion.com"),
         ("Reddit", "https://www.reddit.com")]
OLD = ("navegador", "navegador-cache", "navegador-descarga")      # lo que dejaba el navegador de Qt (2.7 y anteriores)


def base(host):
    p = host.lower().strip(".").split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-2]) <= 3 and len(p[-1]) == 2 else p[-2:])


def is_ad(host):
    p = host.lower().split(".")
    return any(".".join(p[i:]) in ADS for i in range(len(p) - 1))


def local(host):
    return host == "localhost" or ":" in host or bool(re.fullmatch(r"[\d.]+", host)) or "." not in host


def web_url(u):
    return u if core.is_url(u) else ""


def start_page(c, engine, marks):
    """La página de inicio del navegador, con el diseño y los colores de Atrapa."""
    e = html.escape
    js = lambda v: json.dumps(v).replace("</", "<\\/")
    tiles = "".join(f'<a class="tile" href="{e(u)}"><span class="ini">{e(n[0])}</span><span>{e(n)}</span></a>' for n, u in SITES)
    saved = "".join(f'<a class="chip" href="{e(m["url"])}" title="{e(m["url"])}">{e(m["title"][:40])}</a>'
                    for m in marks if core.is_url(m["url"]))
    saved = f'<h2>{e(tr("Tus marcadores"))}</h2><div class="chips">{saved}</div>' if saved else ""
    steps = "".join(f"<li><b>{i}</b><span>{e(t)}</span></li>" for i, t in enumerate(
        (tr('Busca el vídeo o pega su enlace arriba.'), tr('Ábrelo como en cualquier navegador.'),
         tr('Pulsa «Descargar» y elige vídeo o audio.')), 1))
    return f"""<!doctype html><html lang="{LANG}"><head><meta charset="utf-8"><title>Atrapa</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<style>
*{{box-sizing:border-box}} html,body{{margin:0;height:100%}}
body{{background:{c["bg"]};color:{c["text"]};font:15px "Segoe UI Variable Text","Segoe UI",sans-serif;display:flex;justify-content:center;overflow:auto}}
main{{width:min(820px,92vw);padding:9vh 0 40px}}
.brand{{display:flex;align-items:center;gap:16px;margin-bottom:6px}} .brand svg{{width:58px;height:58px}}
.brand h1{{font-size:34px;margin:0;letter-spacing:-.5px}} .sub{{color:{c["dim"]};margin:0 0 26px 74px}}
form{{display:flex;gap:10px;background:{c["panel"]};border:1px solid {c["line"]};border-radius:16px;padding:8px 8px 8px 18px}}
form:focus-within{{border-color:{c["accent"]}}}
input{{flex:1;min-width:0;background:none;border:0;outline:0;color:{c["text"]};font:inherit;font-size:17px}}
input::placeholder{{color:{c["dim"]}}}
button{{background:{c["accent"]};color:{c["onaccent"]};border:0;border-radius:11px;padding:10px 20px;font:inherit;font-weight:700;cursor:pointer}}
button:hover{{background:{c["accenth"]}}}
h2{{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:{c["dim"]};margin:34px 0 12px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.tile{{display:flex;align-items:center;gap:9px;padding:10px 11px;font-size:14px;border-radius:12px;background:{c["panel"]};border:1px solid {c["line"]};color:{c["text"]};text-decoration:none;font-weight:600}}
.tile:hover,.chip:hover{{border-color:{c["accent"]}}}
.ini{{flex:none;width:30px;height:30px;border-radius:9px;display:grid;place-items:center;background:{c["accent"]};color:{c["onaccent"]};font-weight:800}}
.tile span:last-child{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.chips{{display:flex;flex-wrap:wrap;gap:8px}}
.chip{{padding:7px 12px;border-radius:999px;background:{c["panel"]};border:1px solid {c["line"]};color:{c["text"]};text-decoration:none;max-width:260px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
ol{{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(3,1fr);gap:10px}}
li{{background:{c["panel"]};border:1px solid {c["line"]};border-radius:12px;padding:12px;display:flex;gap:10px;align-items:flex-start;color:{c["dim"]}}}
li b{{color:{c["onaccent"]};background:{c["accent"]};border-radius:50%;min-width:22px;height:22px;display:grid;place-items:center;font-size:12px}}
</style></head><body><main>
<div class="brand">{style.LOGO}<h1>Atrapa</h1></div>
<p class="sub">{e(tr('Busca cualquier vídeo o pega un enlace, y descárgalo desde aquí.'))}</p>
<form id="f" autocomplete="off"><input id="q" autofocus placeholder="{e(trf('Busca con {0} o pega un enlace', ENGINE_NAMES[engine]))}">
<button>{e(tr('Buscar'))}</button></form>
<h2>{e(tr('Sitios'))}</h2><div class="tiles">{tiles}</div>
{saved}
<h2>{e(tr('Cómo descargar'))}</h2><ol>{steps}</ol>
</main><script>
document.getElementById('f').addEventListener('submit',ev=>{{ev.preventDefault();const t=document.getElementById('q').value.trim();if(!t)return;
location.href=/^https?:\\/\\//i.test(t)?t:(/^[^\\s]+\\.[^\\s]{{2,}}$/.test(t)?'https://'+t:{js(ENGINES[engine])}+encodeURIComponent(t));}});
</script></body></html>"""


class Browser(Page):
    def __init__(self, app):
        super().__init__(app, None, None)
        self.v.setContentsMargins(12, 12, 12, 12)
        self.view, self.found, self.blocked, self.plain, self.upgraded = None, {}, 0, set(), ""
        self.web, self.hide_id, self.home_next, self.full = None, "", True, None
        for d in OLD:
            shutil.rmtree(core.DATA / d, ignore_errors=True)

    def shown(self):
        if self.web:
            return
        if not core.WIN:
            return self.problem(tr('El navegador integrado solo está disponible en Windows.'))
        if not webview.runtime():
            return self.problem(tr('Falta el motor de Microsoft Edge WebView2, que el navegador necesita. Viene con Windows 10 y 11; si lo quitaste, instálalo desde la página de Microsoft y vuelve a abrir Atrapa.'),
                                tr('Abrir la página de Microsoft'), lambda: QDesktopServices.openUrl(QUrl(webview.RUNTIME_PAGE)))
        self.clear_page()
        c = self.app.colors()
        self.web = webview.WebView(core.DATA / "webview2", c["bg"])
        self.web.on_request, self.web.on_navigate, self.web.on_window = self.request, self.navigating, self.window
        self.web.ready.connect(self.ready)
        self.web.failed.connect(lambda e: self.problem(trf('No se pudo abrir el navegador: {0}', e)))
        self.web.urlChanged.connect(self.moved)
        self.web.titleChanged.connect(self.remember)
        self.web.loadFinished.connect(self.loaded)
        self.web.historyChanged.connect(self.history)
        self.web.fullScreen.connect(self.fullscreen)

        self.icons = []
        def tool(ic, tip, f):
            b = QPushButton()
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.setFixedWidth(40)
            b.setStyleSheet("padding: 7px 0;")
            b.clicked.connect(lambda *_: f())
            self.icons.append((b, ic))
            return b
        self.back = tool("volver", tr('Atrás'), self.web.back)
        self.fwd = tool("adelante", tr('Adelante'), self.web.forward)
        self.again = tool("repetir", tr('Recargar'), self.web.reload)
        self.home = tool("casa", tr('Página de inicio'), self.go_home)
        self.star = tool("estrella", tr('Guardar en marcadores'), self.mark)
        self.books = tool("mas", tr('Marcadores e historial'), self.menu)
        self.star.setCheckable(True)
        self.addr = QLineEdit(placeholderText=tr('Escribe una dirección o busca'))
        self.addr.returnPressed.connect(self.nav)
        self.seen = button("", self.pick, tip=tr('Vídeos y audios encontrados en esta página'))
        self.seen.hide()
        self.get = button(tr('Descargar'), self.grab, True, tip=tr('Descargar el vídeo o audio de esta página'))
        self.tools = QWidget()
        self.tools.setLayout(row(self.back, self.fwd, self.again, self.home, self.addr, self.star, self.books, self.seen, self.get))
        self.v.addWidget(self.tools)
        self.bar = QFrame(objectName="notice")
        self.bar_text, self.bar_go = label("", None, True), button("", lambda: None)
        h = row(self.bar_text, self.bar_go, button(tr('Cerrar'), self.bar.hide), margins=(12, 6, 8, 6))
        h.setStretch(0, 1)
        self.bar.setLayout(h)
        self.bar.hide()
        self.v.addWidget(self.bar)
        self.v.addWidget(self.web, 1)
        self.restyle()
        self.history()
        QTimer.singleShot(0, self.web.start)       # cuando ya está en pantalla y tiene su ventana de Windows

    def clear_page(self):
        while self.v.count():
            it = self.v.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def problem(self, text, action=None, slot=None):
        """En lugar del navegador, un aviso claro de qué pasa."""
        if self.web:
            self.web.close_engine()
            self.web = None
        self.view = None
        self.clear_page()
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 40, 0, 0)
        v.setSpacing(12)
        v.addWidget(label(tr('Navegador'), "h1"), 0, Qt.AlignHCenter)
        why = label(text, "dim", True)
        why.setAlignment(Qt.AlignHCenter)
        why.setMaximumWidth(560)
        v.addWidget(why, 0, Qt.AlignHCenter)
        if action:
            v.addWidget(button(action, slot, True), 0, Qt.AlignHCenter)
        v.addWidget(button(tr('Reintentar'), lambda: (self.clear_page(), self.shown())), 0, Qt.AlignHCenter)
        v.addStretch(1)
        self.v.addWidget(box)

    def ready(self):
        self.view = self.web               # Ajustes mira esto para saber si el navegador ya está abierto
        self.restyle()
        self.sync_ads()
        self.go_home()
        self.web.setFocus()

    def restyle(self):
        """Al cambiar el tema o el color de Atrapa."""
        if not self.web:
            return
        c = self.app.colors()
        for b, ic in self.icons:
            b.setIcon(style.icon(ic, c["dim"], c["accent"]))
        self.web.set_background(c["bg"])
        self.web.set_dark(self.s["tema"] == "oscuro")
        if self.view and self.at_home():
            self.go_home()

    # ----- página de inicio
    def go_home(self):
        marks = self.store.q("select * from marks order by added desc limit 12")
        self.web.html(start_page(self.app.colors(), self.s["engine"] if self.s["engine"] in ENGINES else "duckduckgo", marks))

    def at_home(self):
        return not core.is_url(self.web.url())

    # ----- lo que pide la página
    def navigating(self, url, user):
        """Antes de abrir una página: se pasa a HTTPS si se puede."""
        u = QUrl(url)
        host = u.host()
        if self.s["https"] and u.scheme() == "http" and not local(host) and host not in self.plain:
            self.upgraded = url
            u.setScheme("https")
            if u.port() == 80:
                u.setPort(-1)
            return u.toString()
        return None

    def request(self, url, context):
        """Cada cosa que carga la página. True: se bloquea."""
        u, s = QUrl(url), self.s
        if u.scheme() not in ("http", "https"):
            return False
        if s["adblock"] and is_ad(u.host()):
            self.blocked += 1
            return True
        if s["detect"] and context != webview.DOCUMENT and (context == webview.MEDIA or MEDIA.search(u.path())):
            QTimer.singleShot(0, lambda: self.detect(u))
        return False

    def detect(self, u):
        # En los sitios conocidos vale la propia página: sus trozos sueltos no sirven.
        if not self.web or site_of(self.web.url()) or re.search(r"googlevideo\.com$|fbcdn\.net$|cdninstagram\.com$|tiktokcdn", u.host()):
            return
        key = u.host() + u.path()
        if key not in self.found and len(self.found) < 30:
            self.found[key] = u.toString()
            self.count()

    def count(self):
        n = len(self.found) + bool(self.s["detect"] and site_of(self.web.url()))
        self.seen.setText(tr('Vídeo detectado') if n == 1 else trf('{0} vídeos detectados', n))
        self.seen.setVisible(n > 0)

    def pick(self):
        if not self.found:
            return self.grab()
        m = QMenu(self)
        page, title = self.web.url(), self.web.title()
        for k, u in self.found.items():
            m.addAction(k if len(k) < 70 else k[:30] + "…" + k[-38:], lambda u=u: self.take(u, title, page))
        m.exec(self.seen.mapToGlobal(self.seen.rect().bottomLeft()))

    def take(self, url, title, page):
        o = dict(self.app.pages["inicio"].options(), referer=page)
        if self.app.enqueue([dict(url=url, title=title or url)], o):
            self.app.goto("inicio")

    def window(self, url, user, popup):
        """Pestañas abiertas por ti, en el mismo navegador; ventanas que saltan solas o van a otro sitio, no."""
        if not core.is_url(url) or not self.web:
            return
        u = QUrl(url)
        other = base(u.host()) != base(QUrl(self.web.url()).host())
        if self.s["popblock"] and (not user or popup and other):
            return self.notice(trf('Ventana emergente bloqueada: {0}', u.host()), tr('Abrir'), lambda: self.web.navigate(url))
        self.web.navigate(url)

    def notice(self, text, action, slot):
        self.bar_text.setText(text)
        self.bar_go.setText(action)
        self.bar_go.clicked.disconnect()
        self.bar_go.clicked.connect(lambda *_: (self.bar.hide(), slot()))
        self.bar.show()

    def moved(self, url):
        self.addr.setText(web_url(url))
        self.found.clear()
        self.count()
        self.star.setChecked(bool(self.store.q("select 1 from marks where url=?", url)))
        self.star.setEnabled(core.is_url(url))
        self.sync_ads()

    def sync_ads(self):
        """El estilo que esconde huecos de anuncios va o no según el ajuste (cuenta desde la página siguiente)."""
        if self.s["adblock"] and not self.hide_id:
            self.hide_id = "…"
            self.web.add_script(HIDE_JS, lambda ident: setattr(self, "hide_id", ident))
        elif not self.s["adblock"] and self.hide_id not in ("", "…"):
            self.web.remove_script(self.hide_id)
            self.hide_id = ""

    def history(self):
        self.back.setEnabled(self.web.can_back())
        self.fwd.setEnabled(self.web.can_forward())

    def loaded(self, ok):
        if not ok and self.upgraded:
            u, self.upgraded = QUrl(self.upgraded), ""
            if u.host() == QUrl(self.web.url()).host() or not QUrl(self.web.url()).host():
                self.notice(trf('{0} no funciona con conexión cifrada.', u.host()), tr('Abrir sin cifrar'),
                            lambda: (self.plain.add(u.host()), self.web.navigate(u.toString())))
        elif ok:
            self.upgraded = ""
        if self.s["cookies"] == "atrapa":
            self.save_cookies()

    def fullscreen(self, on):
        """Pantalla completa de un vídeo: solo queda la página."""
        w = self.app
        if on and self.full is None:
            self.full = w.isMaximized()
            for x in (self.tools, self.bar, w.side):
                x.setProperty("was", x.isVisible())
                x.hide()
            self.v.setContentsMargins(0, 0, 0, 0)
            w.showFullScreen()
        elif not on and self.full is not None:
            for x in (self.tools, self.bar, w.side):
                x.setVisible(bool(x.property("was")))
            self.v.setContentsMargins(12, 12, 12, 12)
            w.showMaximized() if self.full else w.showNormal()
            self.full = None

    # ----- historial y marcadores
    def remember(self, title):
        u = self.web.url()
        if core.is_url(u):
            self.store.run("insert or replace into history values(?,?,?)", u, title or u, time.time())
            self.store.run("delete from history where url not in (select url from history order by seen desc limit 1000)")

    def mark(self):
        u = self.web.url()
        if self.star.isChecked() and core.is_url(u):
            self.store.run("insert or replace into marks values(?,?,?)", u, self.web.title() or u, time.time())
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
                m.addAction(i["title"][:60].replace("&", "&&"), lambda u=i["url"]: self.web.navigate(u))
            if not items:
                m.addAction(tr('Vacío')).setEnabled(False)
        m.exec(self.books.mapToGlobal(self.books.rect().bottomLeft()))

    def nav(self):
        t = self.addr.text().strip()
        if not t:
            return self.go_home()
        if not core.is_url(t):
            t = "https://" + t if "." in t and " " not in t else ENGINES[self.s["engine"]] + bytes(QUrl.toPercentEncoding(t)).decode()
        self.web.navigate(t)
        self.web.setFocus()

    def grab(self):
        u = self.web.url()
        if core.is_url(u):
            self.app.goto("inicio")
            self.app.pages["inicio"].open_url(u, False)
        else:
            self.notice(tr('Abre primero la página del vídeo que quieres descargar.'), tr('Vale'), lambda: None)

    # ----- sesión
    def forget(self):
        core.COOKIES.unlink(missing_ok=True)
        if self.view:
            self.web.clear(self.web.reload)
        elif not self.web:
            shutil.rmtree(core.DATA / "webview2", ignore_errors=True)

    def save_cookies(self):
        """Solo se escribe si el usuario eligió usar esta sesión en Ajustes."""
        if self.s["cookies"] == "atrapa" and self.view:
            self.web.cookies(self.write_cookies)

    def write_cookies(self, cookies):
        if self.s["cookies"] != "atrapa":
            return
        out = ["# Netscape HTTP Cookie File"]
        for c in cookies:
            d = c["domain"]
            if not d or any(ch in c["name"] + c["value"] + d + c["path"] for ch in "\t\r\n"):
                continue
            out.append("\t".join([("#HttpOnly_" if c["httponly"] else "") + d, "TRUE" if d.startswith(".") else "FALSE", c["path"] or "/",
                                  "TRUE" if c["secure"] else "FALSE", str(max(0, int(c["expires"]))), c["name"], c["value"]]))
        core.COOKIES.write_text("\n".join(out) + "\n", "utf-8")
