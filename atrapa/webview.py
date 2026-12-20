"""Navegador con el motor de Edge que ya trae Windows (WebView2), en vez de meter otro navegador dentro de Atrapa.

Se habla con WebView2 directamente por COM, con ctypes: solo hace falta WebView2Loader.dll (unos 200 KB, en bin/),
que Microsoft permite redistribuir. El motor en sí (Microsoft Edge WebView2 Runtime) viene con Windows 11 y con
Windows 10 actualizado; si falta, el instalador de Atrapa lo instala.

Las posiciones de los métodos salen de WebView2.h (SDK 1.0.4402.50). No cambian: Microsoft nunca toca una interfaz
ya publicada, solo añade otras nuevas (ICoreWebView2_2, _3...), que se piden con QueryInterface y pueden faltar.
"""
import ctypes, sys, traceback, uuid
from ctypes import wintypes as W
from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget
from . import core

# La página oficial de Microsoft desde la que se instala el motor si falta.
RUNTIME_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/"

HR, P = ctypes.c_long, ctypes.c_void_p
FUNC = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)      # en Windows de 64 bits son lo mismo
WSTR = ctypes.c_wchar_p
E_NOINTERFACE = -2147467262
MEDIA, DOCUMENT = 4, 1                 # COREWEBVIEW2_WEB_RESOURCE_CONTEXT_*


class RECT(ctypes.Structure):
    _fields_ = [("left", W.LONG), ("top", W.LONG), ("right", W.LONG), ("bottom", W.LONG)]


class COLOR(ctypes.Structure):
    _fields_ = [("a", ctypes.c_ubyte), ("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte), ("b", ctypes.c_ubyte)]


class TOKEN(ctypes.Structure):
    _fields_ = [("value", ctypes.c_int64)]


# Interfaz -> método -> (posición en la tabla, lo que recibe además del propio objeto).
# Los resultados [out] se pasan siempre como dirección (P).
T = {
    "ICoreWebView2Environment": {"CreateCoreWebView2Controller": (3, (W.HWND, P)),
                                 "CreateWebResourceResponse": (4, (P, ctypes.c_int, WSTR, WSTR, P))},
    "ICoreWebView2Controller": {"put_IsVisible": (4, (W.BOOL,)), "put_Bounds": (6, (RECT,)), "MoveFocus": (12, (ctypes.c_int,)),
                                "NotifyParentWindowPositionChanged": (23, ()), "Close": (24, ()), "get_CoreWebView2": (25, (P,))},
    "ICoreWebView2Controller2": {"put_DefaultBackgroundColor": (27, (COLOR,))},
    "ICoreWebView2": {"get_Settings": (3, (P,)), "get_Source": (4, (P,)), "Navigate": (5, (WSTR,)), "NavigateToString": (6, (WSTR,)),
                      "add_NavigationStarting": (7, (P, P)), "add_SourceChanged": (11, (P, P)), "add_HistoryChanged": (13, (P, P)),
                      "add_NavigationCompleted": (15, (P, P)), "AddScriptToExecuteOnDocumentCreated": (27, (WSTR, P)),
                      "RemoveScriptToExecuteOnDocumentCreated": (28, (WSTR,)), "Reload": (31, ()), "get_CanGoBack": (38, (P,)),
                      "get_CanGoForward": (39, (P,)), "GoBack": (40, ()), "GoForward": (41, ()), "Stop": (43, ()),
                      "add_NewWindowRequested": (44, (P, P)), "add_DocumentTitleChanged": (46, (P, P)), "get_DocumentTitle": (48, (P,)),
                      "add_ContainsFullScreenElementChanged": (52, (P, P)), "get_ContainsFullScreenElement": (54, (P,)),
                      "add_WebResourceRequested": (55, (P, P)), "AddWebResourceRequestedFilter": (57, (WSTR, ctypes.c_int))},
    "ICoreWebView2_2": {"get_CookieManager": (66, (P,))},
    "ICoreWebView2_13": {"get_Profile": (105, (P,))},
    "ICoreWebView2_22": {"AddWebResourceRequestedFilterWithRequestSourceKinds": (123, (WSTR, ctypes.c_int, ctypes.c_int))},
    "ICoreWebView2Profile": {"put_PreferredColorScheme": (9, (ctypes.c_int,))},
    "ICoreWebView2Profile2": {"ClearBrowsingDataAll": (12, (P,))},
    "ICoreWebView2Settings": {"put_AreDevToolsEnabled": (12, (W.BOOL,))},
    "ICoreWebView2NavigationStartingEventArgs": {"get_Uri": (3, (P,)), "get_IsUserInitiated": (4, (P,)), "put_Cancel": (8, (W.BOOL,))},
    "ICoreWebView2NavigationCompletedEventArgs": {"get_IsSuccess": (3, (P,)), "get_WebErrorStatus": (4, (P,))},
    "ICoreWebView2NewWindowRequestedEventArgs": {"get_Uri": (3, (P,)), "put_Handled": (6, (W.BOOL,)), "get_IsUserInitiated": (8, (P,)),
                                                 "get_WindowFeatures": (10, (P,))},
    "ICoreWebView2WindowFeatures": {"get_HasPosition": (3, (P,)), "get_HasSize": (4, (P,))},
    "ICoreWebView2WebResourceRequestedEventArgs": {"get_Request": (3, (P,)), "put_Response": (5, (P,)), "get_ResourceContext": (7, (P,))},
    "ICoreWebView2WebResourceRequest": {"get_Uri": (3, (P,))},
    "ICoreWebView2CookieManager": {"GetCookies": (5, (WSTR, P)), "DeleteAllCookies": (10, ())},
    "ICoreWebView2CookieList": {"get_Count": (3, (P,)), "GetValueAtIndex": (4, (ctypes.c_uint, P))},
    "ICoreWebView2Cookie": {"get_Name": (3, (P,)), "get_Value": (4, (P,)), "get_Domain": (6, (P,)), "get_Path": (7, (P,)),
                            "get_Expires": (8, (P,)), "get_IsHttpOnly": (10, (P,)), "get_IsSecure": (14, (P,)), "get_IsSession": (16, (P,))},
}
IIDS = {
    "IUnknown": "00000000-0000-0000-c000-000000000046",
    "ICoreWebView2Controller2": "c979903e-d4ca-4228-92eb-47ee3fa96eab",
    "ICoreWebView2_2": "9e8f0cf8-e670-4b5e-b2bc-73e061e3184c",
    "ICoreWebView2_13": "f75f09a8-667e-4983-88d6-c8773f315e84",
    "ICoreWebView2_22": "db75dfc7-a857-4632-a398-6969dde26c0a",
    "ICoreWebView2Profile2": "fa740d4b-5eae-4344-a8ad-74be31925397",
    # Los avisos que nos manda WebView2 (cada uno con su propia interfaz).
    "env": "4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d", "controller": "6c4819f3-c9b7-4260-8127-c9f5bde7f68c",
    "starting": "9adbe429-f36d-432b-9ddc-f8881fbd76e3", "completed": "d33a35bf-1c49-4f98-93ab-006e0533fe1c",
    "source": "3c067f9f-5388-4772-8b48-79f7ef1ab37c", "title": "f5f2b923-953e-4042-9f95-f3a118e1afd4",
    "window": "d4c185fe-c81c-4989-97af-2d3fa7ab5651", "resource": "ab00b74c-15f1-4646-80e8-e76341d25d71",
    "script": "b99369f3-9b11-47b5-bc6f-8e7895fcea17", "cookies": "5a4f5069-5c15-47c3-8646-f4de1c116670",
    "fullscreen": "e45d98b1-afef-45be-8baf-6c7728867f73", "history": "c79a420c-efd9-4058-9295-3e8b4bcab645",
    "cleared": "e9710a06-1d1d-49b2-8234-226f35846ae5",
}
IID = {k: uuid.UUID(v).bytes_le for k, v in IIDS.items()}
_protos = {}


def _call(ptr, index, types, *args, check=True):
    key = tuple(types)
    if key not in _protos:
        _protos[key] = FUNC(HR, P, *types)
    fn = _protos[key](ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(P)))[0][index])
    hr = fn(ptr, *args)
    if check and hr < 0:
        raise OSError(f"WebView2: error 0x{hr & 0xFFFFFFFF:08X}")
    return hr


class Com:
    """Un objeto de WebView2. own=True: es nuestro y se suelta al dejar de usarse."""

    def __init__(self, ptr, kind, own=True):
        self.ptr, self.kind, self.own = ptr, kind, own

    def __call__(self, name, *args):
        index, types = T[self.kind][name]
        return _call(self.ptr, index, types, *args)

    def value(self, name, ctype=W.BOOL):
        v = ctype()
        self(name, ctypes.addressof(v))
        return v.value

    def text(self, name):
        v = P()
        self(name, ctypes.addressof(v))
        try:
            return ctypes.wstring_at(v.value) if v.value else ""
        finally:
            ctypes.windll.ole32.CoTaskMemFree(v)

    def obj(self, name, kind):
        v = P()
        self(name, ctypes.addressof(v))
        return Com(v.value, kind) if v.value else None

    def query(self, kind):
        """La misma cosa vista con una interfaz más nueva, o None si este Windows aún no la tiene."""
        v, iid = P(), ctypes.create_string_buffer(IID[kind], 16)
        hr = _call(self.ptr, 0, (P, P), ctypes.addressof(iid), ctypes.addressof(v), check=False)
        return Com(v.value, kind) if hr >= 0 and v.value else None

    @classmethod
    def keep(cls, ptr, kind):
        """Guardar un objeto que WebView2 solo nos presta en un aviso."""
        _call(ptr, 1, (), check=False)
        return cls(ptr, kind)

    def __del__(self):
        if self.own and self.ptr:
            try:
                _call(self.ptr, 2, (), check=False)
            except Exception:
                pass
            self.ptr = None


# ---------- avisos de WebView2 hacia Atrapa (objetos COM hechos a mano) ----------
_live = {}


class _Obj(ctypes.Structure):
    _fields_ = [("vtbl", P)]


def _qi(this, riid, out):
    h, want = _live.get(this), ctypes.string_at(riid, 16)
    slot = ctypes.cast(out, ctypes.POINTER(P))
    if h and want in (IID["IUnknown"], h.iid):
        h.refs += 1
        slot[0] = this
        return 0
    slot[0] = None
    return E_NOINTERFACE


def _addref(this):
    h = _live.get(this)
    if h:
        h.refs += 1
        return h.refs
    return 1


def _release(this):
    h = _live.get(this)
    if not h:
        return 0
    h.refs -= 1
    if h.refs <= 0:
        _live.pop(this, None)
    return max(h.refs, 0)


def _invoke(this, a, b):
    h = _live.get(this)
    if h:
        try:
            h.fn(a, b)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            core_log()
    return 0


def core_log():
    try:
        with open(core.DATA / "errores.log", "a", encoding="utf-8") as f:
            traceback.print_exc(file=f)
    except OSError:
        pass


_QI = FUNC(HR, P, P, P)(_qi)
_REF = FUNC(W.ULONG, P)(_addref)
_UNREF = FUNC(W.ULONG, P)(_release)
# Dos formas de aviso: (HRESULT, resultado) cuando termina algo que pedimos, (quién, detalles) en los eventos.
_INVOKE = {True: FUNC(HR, P, HR, P)(_invoke), False: FUNC(HR, P, P, P)(_invoke)}
_VTBL = {k: (P * 4)(*(ctypes.cast(f, P) for f in (_QI, _REF, _UNREF, inv))) for k, inv in _INVOKE.items()}


class Handler:
    def __init__(self, kind, fn, done=False):
        self.iid, self.fn, self.refs = IID[kind], fn, 1
        self.obj = _Obj(ctypes.addressof(_VTBL[done]))
        self.ptr = ctypes.addressof(self.obj)
        _live[self.ptr] = self

    def drop(self):
        """Ya se lo hemos pasado a WebView2, que se queda su propia referencia."""
        _release(self.ptr)


# ---------- el motor ----------
_loader = None


def loader():
    global _loader
    if _loader is None:
        dll = ctypes.WinDLL(str(core.BIN / "WebView2Loader.dll"))
        dll.CreateCoreWebView2EnvironmentWithOptions.argtypes = (WSTR, WSTR, P, P)
        dll.CreateCoreWebView2EnvironmentWithOptions.restype = HR
        dll.GetAvailableCoreWebView2BrowserVersionString.argtypes = (WSTR, P)
        dll.GetAvailableCoreWebView2BrowserVersionString.restype = HR
        _loader = dll
    return _loader


def runtime():
    """La versión del motor de Edge instalada en Windows, o "" si no hay."""
    if not core.WIN:
        return ""
    try:
        v = P()
        if loader().GetAvailableCoreWebView2BrowserVersionString(None, ctypes.addressof(v)) < 0 or not v.value:
            return ""
        try:
            return ctypes.wstring_at(v.value)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(v)
    except OSError:
        return ""


def _hex(c):
    return COLOR(255, int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


class WebView(QWidget):
    """La página web dentro de Atrapa. WebView2 dibuja en una ventanita de Windows hija de este widget."""
    ready = Signal()
    failed = Signal(str)
    urlChanged = Signal(str)
    titleChanged = Signal(str)
    loadFinished = Signal(bool)
    historyChanged = Signal()
    fullScreen = Signal(bool)

    def __init__(self, folder, background="#101314"):
        super().__init__()
        self.setAttribute(Qt.WA_NativeWindow)
        self.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.setFocusPolicy(Qt.StrongFocus)
        self.folder, self.bg = str(folder), background
        self.env = self.ctl = self.web = None
        self.events, self.watched = [], None
        # Lo decide quien usa el navegador (atrapa/browser.py):
        self.on_request = lambda url, context: False         # True: no se carga (anuncios)
        self.on_navigate = lambda url, user: None             # otra dirección: se va ahí en su lugar
        self.on_window = lambda url, user, popup: None        # la página quiere abrir una ventana nueva

    # ----- arranque
    def start(self):
        if self.env or not core.WIN:
            return
        ctypes.windll.ole32.CoInitializeEx(None, 2)      # Qt ya lo hace; si no, WebView2 lo necesita
        self.env = True                                    # en marcha: no se pide dos veces
        h = Handler("env", self._env_ready, True)
        try:
            hr = loader().CreateCoreWebView2EnvironmentWithOptions(None, self.folder, None, h.ptr)
        except OSError as e:
            self.env = None
            return self.failed.emit(str(e))
        h.drop()
        if hr < 0:
            self._fail(hr)

    def _fail(self, hr):
        self.env = None                                    # se puede volver a intentar
        self.failed.emit(f"0x{hr & 0xFFFFFFFF:08X}")

    def _env_ready(self, hr, env):
        if hr < 0 or not env:
            return self._fail(hr)
        self.env = Com.keep(env, "ICoreWebView2Environment")
        h = Handler("controller", self._controller_ready, True)
        self.env("CreateCoreWebView2Controller", int(self.winId()), h.ptr)
        h.drop()

    def _controller_ready(self, hr, ctl):
        if hr < 0 or not ctl:
            return self._fail(hr)
        self.ctl = Com.keep(ctl, "ICoreWebView2Controller")
        self.web = self.ctl.obj("get_CoreWebView2", "ICoreWebView2")
        self.web2 = self.web.query("ICoreWebView2_2")
        self.web13 = self.web.query("ICoreWebView2_13")
        self.profile = self.web13.obj("get_Profile", "ICoreWebView2Profile") if self.web13 else None
        self.set_background(self.bg)
        self.web.obj("get_Settings", "ICoreWebView2Settings")("put_AreDevToolsEnabled", 0)
        on = self._on
        on("add_NavigationStarting", "starting", self._starting)
        on("add_NavigationCompleted", "completed", lambda s, a: self.loadFinished.emit(
            bool(Com(a, "ICoreWebView2NavigationCompletedEventArgs", False).value("get_IsSuccess"))))
        on("add_SourceChanged", "source", lambda s, a: self.urlChanged.emit(self.url()))
        on("add_DocumentTitleChanged", "title", lambda s, a: self.titleChanged.emit(self.title()))
        on("add_HistoryChanged", "history", lambda s, a: self.historyChanged.emit())
        on("add_NewWindowRequested", "window", self._window)
        on("add_ContainsFullScreenElementChanged", "fullscreen", lambda s, a: self.fullScreen.emit(
            bool(self.web.value("get_ContainsFullScreenElement"))))
        on("add_WebResourceRequested", "resource", self._resource)
        w22 = self.web.query("ICoreWebView2_22")
        if w22:     # también lo que piden los iframes, que es donde suelen ir los anuncios
            w22("AddWebResourceRequestedFilterWithRequestSourceKinds", "*", 0, -1)
        else:
            self.web("AddWebResourceRequestedFilter", "*", 0)
        self.watched = self.window()
        self.watched.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.close_engine)
        self._fit()
        self.ctl("put_IsVisible", int(self.isVisible()))
        self.ready.emit()

    def _on(self, add, kind, fn):
        h, token = Handler(kind, fn), TOKEN()
        self.web(add, h.ptr, ctypes.addressof(token))
        self.events.append(h)

    # ----- eventos
    def _starting(self, sender, args):
        a = Com(args, "ICoreWebView2NavigationStartingEventArgs", False)
        other = self.on_navigate(a.text("get_Uri"), bool(a.value("get_IsUserInitiated")))
        if other:
            a("put_Cancel", 1)
            QTimer.singleShot(0, lambda: self.navigate(other))

    def _window(self, sender, args):
        a = Com(args, "ICoreWebView2NewWindowRequestedEventArgs", False)
        url, user = a.text("get_Uri"), bool(a.value("get_IsUserInitiated"))
        f = a.obj("get_WindowFeatures", "ICoreWebView2WindowFeatures")
        popup = bool(f and (f.value("get_HasPosition") or f.value("get_HasSize")))
        a("put_Handled", 1)          # nunca se abre otra ventana: Atrapa decide qué hacer
        QTimer.singleShot(0, lambda: self.on_window(url, user, popup))

    def _resource(self, sender, args):
        a = Com(args, "ICoreWebView2WebResourceRequestedEventArgs", False)
        req = a.obj("get_Request", "ICoreWebView2WebResourceRequest")
        if req and self.on_request(req.text("get_Uri"), a.value("get_ResourceContext", ctypes.c_int)):
            r = P()
            self.env("CreateWebResourceResponse", None, 403, "Blocked", "", ctypes.addressof(r))
            if r.value:
                a("put_Response", r.value)
                Com(r.value, "IUnknown")      # se suelta al salir

    # ----- lo que se le puede pedir
    def navigate(self, url):
        if self.web:
            self.web("Navigate", url)

    def html(self, text):
        if self.web:
            self.web("NavigateToString", text)

    def url(self):
        return self.web.text("get_Source") if self.web else ""

    def title(self):
        return self.web.text("get_DocumentTitle") if self.web else ""

    def back(self):
        self.web and self.web("GoBack")

    def forward(self):
        self.web and self.web("GoForward")

    def reload(self):
        self.web and self.web("Reload")

    def can_back(self):
        return bool(self.web and self.web.value("get_CanGoBack"))

    def can_forward(self):
        return bool(self.web and self.web.value("get_CanGoForward"))

    def add_script(self, js, done):
        """Código que se ejecuta en cada página al empezar a cargarla; done recibe su identificador."""
        h = Handler("script", lambda hr, ident: hr >= 0 and ident and done(ctypes.wstring_at(ident)), True)
        self.web("AddScriptToExecuteOnDocumentCreated", js, h.ptr)
        h.drop()

    def remove_script(self, ident):
        self.web and self.web("RemoveScriptToExecuteOnDocumentCreated", ident)

    def set_background(self, color):
        self.bg = color
        c2 = self.ctl and self.ctl.query("ICoreWebView2Controller2")
        if c2:
            c2("put_DefaultBackgroundColor", _hex(color))

    def set_dark(self, dark):
        if getattr(self, "profile", None):
            self.profile("put_PreferredColorScheme", 2 if dark else 1)

    def cookies(self, done):
        """Todas las cookies del navegador: done recibe una lista de diccionarios."""
        if not (self.web and self.web2):
            return
        def got(hr, lst):
            out = []
            if hr >= 0 and lst:
                lst = Com(lst, "ICoreWebView2CookieList", False)
                for i in range(lst.value("get_Count", ctypes.c_uint)):
                    v = P()
                    lst("GetValueAtIndex", i, ctypes.addressof(v))
                    c = Com(v.value, "ICoreWebView2Cookie")
                    out.append(dict(name=c.text("get_Name"), value=c.text("get_Value"), domain=c.text("get_Domain"),
                                    path=c.text("get_Path"), expires=0 if c.value("get_IsSession") else c.value("get_Expires", ctypes.c_double),
                                    httponly=bool(c.value("get_IsHttpOnly")), secure=bool(c.value("get_IsSecure"))))
            done(out)
        h = Handler("cookies", got, True)
        self.web2.obj("get_CookieManager", "ICoreWebView2CookieManager")("GetCookies", "", h.ptr)
        h.drop()

    def clear(self, done=lambda: None):
        """Cierra la sesión en todos los sitios: cookies, caché y datos guardados."""
        if self.web2:
            self.web2.obj("get_CookieManager", "ICoreWebView2CookieManager")("DeleteAllCookies")
        p2 = self.profile and self.profile.query("ICoreWebView2Profile2")
        if p2:
            h = Handler("cleared", lambda *_: done(), True)
            p2("ClearBrowsingDataAll", h.ptr)
            h.drop()
        else:
            done()

    def close_engine(self):
        if self.ctl:
            try:
                self.ctl("Close")
            except OSError:
                pass
            self.ctl = self.web = self.web2 = self.web13 = self.profile = None

    # ----- encajar la ventanita de WebView2 en el widget
    def _fit(self):
        if self.ctl:
            r = self.devicePixelRatioF()
            self.ctl("put_Bounds", RECT(0, 0, round(self.width() * r), round(self.height() * r)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def showEvent(self, e):
        super().showEvent(e)
        if self.ctl:
            self.ctl("put_IsVisible", 1)
            self._fit()

    def hideEvent(self, e):
        super().hideEvent(e)
        if self.ctl:
            self.ctl("put_IsVisible", 0)        # deja de gastar mientras no se ve

    def focusInEvent(self, e):
        super().focusInEvent(e)
        if self.ctl:
            self.ctl("MoveFocus", 0)

    def eventFilter(self, obj, e):
        if obj is self.watched and self.ctl and e.type() == QEvent.Move:
            self.ctl("NotifyParentWindowPositionChanged")
        return False
