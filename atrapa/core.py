"""Motor de Atrapa: ajustes, base de datos, cola de descargas y conversiones."""
import hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QStandardPaths, QTimer, Signal
from . import idioma
from .idioma import tr, trf

APP = "Atrapa"
VERSION = "2.10"
REPO = "aratio-nipido/Atrapa"     # donde se publican las versiones
RUNTIME = 3                       # sube solo cuando cambian Python, Qt, ffmpeg o lo que hay en bin/: entonces hace falta el instalador completo
DEVELOPER = "Adam"
# Código del formulario de Formspree que recibe las opiniones. Vacío: no se pregunta nada al desinstalar.
BUZON = ""
# Dirección del buzón de TallerAdam que recibe los informes de errores (informe.py). Vacía: no se pregunta nada.
BUZON_ERRORES = os.environ.get("ATRAPA_BUZON", "")
WIN = sys.platform == "win32"
ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
DATA = Path(os.environ.get("ATRAPA_DATA") or (Path(os.environ.get("APPDATA", Path.home() / ".config")) / APP))
DATA.mkdir(parents=True, exist_ok=True)
COOKIES = DATA / "cookies.txt"

VIDEO_EXT = {"mp4", "mkv", "webm", "mov", "avi", "m4v", "flv", "ts"}
AUDIO_EXT = {"mp3", "m4a", "opus", "ogg", "wav", "flac", "aac"}


def _videos_dir():
    return QStandardPaths.writableLocation(QStandardPaths.MoviesLocation) or str(Path.home())


DEFAULTS = {
    "folder": "", "subfolders": True, "concurrent": 3, "limit_kb": 0, "tema": "oscuro", "accent": "mango", "auto": False,
    "quick_folder": "", "recent_folders": [], "last_rate": "320", "sort": "nuevas",
    "container": "mp4", "audio_format": "mp3", "last_mode": "video", "last_quality": "1080",
    "sub_langs": "es,en", "subs": False, "sub_auto": True, "embed_meta": True, "embed_thumb": True,
    "sponsorblock": "no", "cookies": "no", "proxy": "", "clipboard": True, "tray": True,
    "notify": True, "template": "%(title).150B [%(id)s].%(ext)s", "follow_hours": 6,
    "fragments": 4, "h264": True,
    "near_quality": True, "force_mp4": False, "mobile_block": False, "adaptive": True, "speed_seen": 0,
    "quiet": False, "quiet_from": "09:00", "quiet_to": "18:00", "quiet_kb": 500, "proxies": [], "geo": False, "geo_country": "",
    "timeout": 30, "retries": 10, "chunk_mb": 0, "hw": True, "bg_audio": True, "updates": True, "skip_version": "",
    "engine": "duckduckgo", "adblock": True, "popblock": True, "detect": True, "https": True,
    "motor_auto": True, "motor_checked": 0.0, "idioma": "auto", "intro": True,
    # Recuento anónimo (recuento.py): "" sin contestar, "si" o "no"; si ya se contó este equipo y el último mes contado
    "recuento": "", "recuento_alta": False, "recuento_mes": "",
    "informes": True,             # proponer el envío de un informe cuando algo falla (informe.py)
}
TEMPLATES = [(tr('Título'), "%(title).150B [%(id)s].%(ext)s"),
             (tr('Canal - Título'), "%(channel,uploader|Sin canal).60B - %(title).120B [%(id)s].%(ext)s"),
             (tr('Fecha - Título'), "%(upload_date>%Y-%m-%d|Sin fecha)s %(title).150B [%(id)s].%(ext)s")]
# Valores admitidos al leer ajustes guardados o importados.
LIMITS = {"concurrent": (1, 8), "fragments": (1, 16), "limit_kb": (0, 999999), "quiet_kb": (50, 999999), "timeout": (5, 180),
          "retries": (0, 50), "chunk_mb": (0, 100), "follow_hours": (1, 168)}
CHOICES = {"recuento": ("", "si", "no"), "tema": ("claro", "oscuro"), "container": ("mp4", "mkv", "webm"), "audio_format": ("mp3", "m4a", "opus", "flac", "wav"),
           "sponsorblock": ("no", "marcar", "quitar"), "cookies": ("no", "atrapa", "firefox", "edge", "chrome"),
           "engine": ("duckduckgo", "google", "bing", "brave"), "idioma": tuple(k for k, _n in idioma.LANGS), "template": tuple(t for _n, t in TEMPLATES)}


def clean(saved):
    """Se queda solo con los ajustes conocidos y con valores válidos."""
    out = {}
    for k, v in (saved.items() if isinstance(saved, dict) else ()):
        if k not in DEFAULTS or type(v) is not type(DEFAULTS[k]):
            continue
        if k in LIMITS and not LIMITS[k][0] <= v <= LIMITS[k][1] or k in CHOICES and v not in CHOICES[k]:
            continue
        if isinstance(v, list) and not all(isinstance(x, str) for x in v):
            continue
        if k in ("quiet_from", "quiet_to") and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            continue
        out[k] = v
    return out


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        self.path = DATA / "ajustes.json"
        try:
            saved = json.loads(self.path.read_text("utf-8"))
            self.update(clean(saved))
            if isinstance(saved, dict) and "idioma" not in saved:
                self["idioma"] = "es"         # quien ya usaba Atrapa lo tenía en español
        except (OSError, ValueError):
            pass
        if not self["folder"]:
            self["folder"] = str(Path(_videos_dir()) / APP)

    def replace_all(self, new):
        folder = self["folder"]
        own = {k: self[k] for k in ("recuento", "recuento_alta", "recuento_mes", "informes")}   # son de este equipo: ni se importan ni se restablecen
        self.clear()
        self.update(json.loads(json.dumps(DEFAULTS)))
        self.update(clean(new))
        self.update(own)
        self["folder"] = self["folder"] or folder
        self.put("folder", self["folder"])

    def put(self, key, value):
        self[key] = value
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(self), ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(self.path)


class Store:
    COLS = ("url", "title", "channel", "duration", "thumb", "options", "status", "progress",
            "file", "size", "error", "created", "start_at", "detail")

    def __init__(self, path=None):
        self.db = sqlite3.connect(path or DATA / "atrapa.db")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        create table if not exists items(id integer primary key, url text, title text, channel text,
          duration real, thumb text, options text, status text, progress real default 0, file text,
          size integer default 0, error text, created real, start_at real default 0);
        create table if not exists follows(id integer primary key, url text unique, name text, checked real default 0);
        create table if not exists seen(follow integer, vid text, url text, title text, thumb text, duration real,
          isnew integer, primary key(follow, vid));
        create table if not exists history(url text primary key, title text, seen real);
        create table if not exists marks(url text primary key, title text, added real);
        """)
        if "detail" not in [x[1] for x in self.db.execute("pragma table_info(items)")]:
            self.db.execute("alter table items add column detail text default ''")
        # Si el programa se cerró a medias, lo activo vuelve a la cola en pausa.
        self.db.execute("update items set status='pausada' where status='activa'")
        self.db.commit()

    def q(self, sql, *a):
        return [dict(r) for r in self.db.execute(sql, a)]

    def run(self, sql, *a):
        cur = self.db.execute(sql, a)
        self.db.commit()
        return cur.lastrowid

    def add(self, **kw):
        kw.setdefault("created", time.time())
        keys = [k for k in kw if k in self.COLS]
        return self.run(f"insert into items({','.join(keys)}) values({','.join('?' * len(keys))})", *[kw[k] for k in keys])

    def add_many(self, rows):
        """Varios elementos con un solo guardado en disco."""
        with self.db:
            for kw in rows:
                kw.setdefault("created", time.time())
                keys = [k for k in kw if k in self.COLS]
                self.db.execute(f"insert into items({','.join(keys)}) values({','.join('?' * len(keys))})", [kw[k] for k in keys])

    def update(self, id_, **kw):
        keys = [k for k in kw if k in self.COLS]
        if not keys:
            return
        self.run(f"update items set {','.join(k + '=?' for k in keys)} where id=?", *[kw[k] for k in keys], id_)

    def item(self, id_):
        r = self.q("select * from items where id=?", id_)
        return r[0] if r else None


# ---------- utilidades ----------
def is_url(text):
    try:
        u = urlparse(text.strip())
        return u.scheme in ("http", "https") and bool(u.hostname) and " " not in text.strip()
    except ValueError:
        return False


def find_urls(text):
    out = []
    for u in re.findall(r"https?://[^\s<>\"']+", text):
        if is_url(u) and u not in out:
            out.append(u)
    return out


def _host_is(host, name):
    return host == name or host.endswith("." + name)


def normalize(url):
    """Un canal de YouTube sin pestaña se abre por su lista de vídeos."""
    u = urlparse(url)
    if _host_is(u.hostname or "", "youtube.com") and re.fullmatch(r"/(@[^/]+|(channel|c|user)/[^/]+)/?", u.path):
        return f"https://www.youtube.com{u.path.rstrip('/')}/videos"
    return url


def list_url(url):
    """Si el enlace es de un vídeo dentro de una lista, devuelve el de la lista."""
    u = urlparse(url)
    q = parse_qs(u.query)
    if _host_is(u.hostname or "", "youtube.com") and "v" in q and "list" in q:
        return "https://www.youtube.com/playlist?list=" + q["list"][0]
    return None


def is_list(url):
    """Listas y canales de YouTube: hay que elegir sus vídeos, no bajarlos como uno."""
    u = urlparse(normalize(url))
    return _host_is(u.hostname or "", "youtube.com") and (u.path == "/playlist" or u.path.endswith(("/videos", "/shorts", "/streams", "/playlists")))


def parse_time(s):
    s = s.strip()
    if not s:
        return None
    if not re.fullmatch(r"\d+(:\d{1,2}){0,2}(\.\d+)?", s):
        raise ValueError(tr('Escribe el tiempo como 1:23 o 0:01:23'))
    t = 0.0
    for p in s.split(":"):
        t = t * 60 + float(p)
    return t


def fmt_time(sec):
    if not sec:
        return ""
    s = int(sec)
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def fmt_size(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            text = f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}"
            return text.replace(".", ",") if idioma.LANG == "es" else text
        n /= 1024


def tool(name):
    local = BIN / (name + (".exe" if WIN else ""))
    return str(local) if local.exists() else shutil.which(name)


def js_runtime():
    """Lo que resuelve los retos de YouTube. Desde la 2.7 es QuickJS (2 MB); antes, Deno (100 MB)."""
    qjs = tool("qjs")
    if qjs:
        return ["--js-runtimes", f"quickjs:{qjs}"]
    deno = tool("deno") or Path(sys.executable).with_name("deno.exe" if WIN else "deno")
    return ["--js-runtimes", f"deno:{deno}"] if Path(deno).exists() else []


def python_exe():
    p = Path(sys.executable)
    if p.name.lower() == "pythonw.exe":  # python.exe sí tiene salida de texto que leer
        p = p.with_name("python.exe")
    return str(p)


def env():
    e = QProcessEnvironment.systemEnvironment()
    for k, v in {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "NO_COLOR": "1"}.items():
        e.insert(k, v)
    return e


def kill_tree(proc, wait=False):
    """Corta un proceso y los que haya abierto. Sin wait no se espera: su señal finished llega después,
    y así la ventana no se queda congelada al pausar o quitar varias descargas."""
    kill_many([proc], wait)


def kill_many(procs, wait=False):
    procs = [p for p in procs if p.state() != QProcess.NotRunning]
    if not procs:
        return
    if WIN:
        cmd = ["taskkill", "/T", "/F"]
        for p in procs:
            cmd += ["/PID", str(p.processId())]
        if wait:
            subprocess.run(cmd, creationflags=0x08000000, capture_output=True)
        else:
            subprocess.Popen(cmd, creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        for p in procs:
            p.kill()
    if wait:
        for p in procs:
            p.waitForFinished(3000)


def friendly(err):
    lines = [l for l in err.splitlines() if "ERROR" in l] or [l for l in err.splitlines() if l.strip()][-1:]
    msg = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", lines[-1]) if lines else tr('Error desconocido')
    low = msg.lower()
    hints = [
        (("not a bot", "sign in", "login", "log in", "cookies"), tr('El sitio pide iniciar sesión. Entra en el Navegador de Atrapa y elige esa sesión en Ajustes > Avanzado.')),
        (("drm",), tr('Este vídeo está protegido con DRM y no se puede descargar.')),
        (("unsupported url",), tr('No he encontrado ningún vídeo en esta página.')),
        (("private video",), tr('El vídeo es privado.')),
        (("requested format is not available",), tr('No está en la calidad que elegiste.')),
        (("not available", "unavailable", "removed"), tr('El vídeo no está disponible o se ha retirado.')),
        (("getaddrinfo", "resolve", "timed out", "urlopen", "unable to connect"), tr('No se pudo conectar. Revisa la conexión a Internet.')),
        (("no space left",), tr('No queda espacio en el disco.')),
        (("404",), tr('Esa página no existe. Revisa el enlace.')),
        (("403",), tr('El sitio rechazó la descarga. Prueba a actualizar el motor en Ajustes > Acerca de.')),
        (("ffmpeg",), tr('Falta ffmpeg o ha fallado. Vuelve a ejecutar el instalador.')),
    ]
    for keys, text in hints:
        if any(k in low for k in keys):
            return f"{text}\n({msg[:300]})"
    return msg[:400]


# Fallos que ya se explican solos y que Adam no puede arreglar: no se propone enviarlos.
NORMAL = ("not a bot", "sign in", "login", "log in", "cookies", "drm", "unsupported url", "private video", "requested format is not available",
          "not available", "unavailable", "removed", "getaddrinfo", "resolve", "timed out", "urlopen", "unable to connect", "no space left", "404")
al_fallar = [None]                    # lo pone la ventana: función(línea, detalle)


def avisa_fallo(que, err, url=""):
    """Propone enviar un informe si el fallo parece de Atrapa o de su motor. De la descarga solo va el sitio, no el enlace."""
    lines = [l.strip() for l in err.splitlines() if l.strip()]
    line = next((l for l in reversed(lines) if "ERROR" in l), lines[-1] if lines else "")
    if not al_fallar[0] or not line or any(k in line.lower() for k in NORMAL):
        return
    line = re.sub(r"^ERROR:\s*", "", line)
    line = re.sub(r"^(\[[^\]]+\]\s*)?[\w-]+: ", r"\1", line)       # el código del vídeo
    host = (urlparse(url).hostname or "").removeprefix("www.")
    al_fallar[0](f"{que}: {line}", f"Sitio: {host}" if host else "")


# ---------- órdenes de yt-dlp ----------
_turn = [0]


def quiet_now(s, now=None):
    """¿Estamos dentro del horario tranquilo? Admite tramos que pasan de medianoche."""
    if not s["quiet"]:
        return False
    t, a, b = now or time.strftime("%H:%M"), s["quiet_from"], s["quiet_to"]
    return a <= t < b if a <= b else t >= a or t < b


def rate_kb(s, share=None):
    """KB/s para cada descarga: el límite general se reparte entre las que bajan a la vez (share).
    Sin share se supone que todos los huecos están ocupados."""
    tops = [x for x in (s["limit_kb"], s["quiet_kb"] if quiet_now(s) else 0) if x]
    return max(10, min(tops) // max(1, share or s["concurrent"])) if tops else 0


def parts(s):
    if not s["adaptive"]:
        return s["fragments"]
    mb = s["speed_seen"] / 1024
    return 4 if not mb else 2 if mb < 1 else 4 if mb < 5 else 8 if mb < 20 else 12


def next_proxy(s):
    if s["proxies"]:
        _turn[0] += 1
        return s["proxies"][_turn[0] % len(s["proxies"])]
    return s["proxy"]


def base_args(s):
    a = ["-m", "yt_dlp", "--ignore-config", "--no-colors", "--socket-timeout", str(s["timeout"]),
         "--xff", (s["geo_country"] or "default") if s["geo"] else "never"]
    ff = tool("ffmpeg")
    if ff:
        a += ["--ffmpeg-location", str(Path(ff).parent)]
    a += js_runtime()
    proxy = next_proxy(s)
    if proxy:
        a += ["--proxy", proxy]
    if s["cookies"] == "atrapa":
        if COOKIES.exists():
            a += ["--cookies", str(COOKIES)]
    elif s["cookies"] != "no":
        a += ["--cookies-from-browser", s["cookies"]]
    return a


def probe_args(s, target, limit=None):
    a = base_args(s) + ["-J", "--flat-playlist", "--no-playlist", "--no-warnings"]
    if limit:
        a += ["--playlist-end", str(limit)]
    return a + ["--", target]


def download_args(s, item, rate=None):
    o = json.loads(item["options"])
    if o["mode"] == "video" and s["force_mp4"]:
        o["format"] = "mp4"
    folder = Path(o.get("folder") or s["folder"])
    if s["subfolders"] and not o.get("folder"):
        folder /= "Audio" if o["mode"] == "audio" else "Vídeo"
    if o.get("list"):
        folder /= re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", o["list"])[:80].strip(" .") or "Lista"
    # Calidad y recorte van en el nombre para que dos versiones del mismo vídeo no se pisen.
    tag = "%(height& {}p|)s" if o["mode"] == "video" else ""
    if o.get("start") is not None or o.get("end") is not None:
        tag += " recorte " + f"{fmt_time(o.get('start')) or '0.00'}-{fmt_time(o.get('end')) or 'final'}".replace(":", ".")
    name = s["template"].replace(".%(ext)s", tag + ".%(ext)s")
    a = base_args(s) + [
        "--no-playlist", "--newline", "--progress", "--no-quiet", "--no-simulate", "--continue", "--windows-filenames",
        "--retries", str(s["retries"]), "--fragment-retries", str(max(10, s["retries"])), "-N", str(parts(s)), "-P", str(folder), "-o", name,
        "--progress-template", "download:@@P|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|"
        "%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s|%(info.vcodec)s|%(info.acodec)s",
        "--progress-template", "postprocess:@@S|%(progress.status)s|%(progress.postprocessor)s",
        "--print", "before_dl:@@I|%(.{title,height,width,duration,channel,uploader,thumbnail})j", "--print", "before_dl:@@N|%(filename)s", "--print", "after_move:@@F|%(filepath)s"]
    rate = rate_kb(s) if rate is None else rate
    if rate:
        a += ["-r", f"{rate}K"]
    if s["chunk_mb"]:
        a += ["--http-chunk-size", f"{s['chunk_mb']}M"]
    if o.get("referer"):
        a += ["--referer", o["referer"]]
    if o["mode"] == "audio":
        a += ["-f", "ba/b", "-x", "--audio-format", o["format"], "--audio-quality", o.get("rate", "320") + "K" if o["format"] in ("mp3", "m4a", "opus") else "0"]
    else:
        sort = [] if o["quality"] == "max" else [f"res:{o['quality']}"]
        if s["h264"] and o["format"] == "mp4" and o["quality"] != "max":
            sort += ["vcodec:h264", "acodec:aac"]
        q = o["quality"]
        exact = f"bv*[height={q}]+ba/bv*[width={q}]+ba/b[height={q}]/b[width={q}]"
        a += ["-f", exact if o.get("exact") and q != "max" else "bv*+ba/b", "--merge-output-format", o["format"], "--remux-video", o["format"]]
        if sort:
            a += ["-S", ",".join(sort)]
        if o.get("subs"):
            a += ["--write-subs", "--sub-langs", s["sub_langs"], "--embed-subs"]
            if s["sub_auto"]:
                a += ["--write-auto-subs"]
    if s["embed_meta"]:
        a += ["--embed-metadata"]
    if s["embed_thumb"] and o["format"] in ("mp4", "mkv", "mp3", "m4a", "opus", "flac"):
        a += ["--embed-thumbnail", "--convert-thumbnails", "jpg"]
    if s["sponsorblock"] == "quitar":
        a += ["--sponsorblock-remove", "default"]
    elif s["sponsorblock"] == "marcar":
        a += ["--sponsorblock-mark", "default"]
    if o.get("start") is not None or o.get("end") is not None:
        end = o["end"] if o.get("end") is not None else "inf"
        a += ["--download-sections", f"*{o.get('start') or 0}-{end}", "--force-keyframes-at-cuts"]
    return a + ["--", item["url"]]


class JsonJob(QObject):
    """Consulta a yt-dlp en segundo plano; emite el resultado o un error legible."""
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, args, parent=None, timeout=90):
        super().__init__(parent)
        self.cancelled = False
        self.url = args[-1] if args else ""
        # Si el sitio no contesta, no se queda "Leyendo el enlace…" para siempre.
        self.clock = QTimer(self, singleShot=True, interval=timeout * 1000, timeout=self._late)
        self.clock.start()
        self.p = QProcess(self)
        self.p.setProcessEnvironment(env())
        self.p.finished.connect(self._end)
        self.p.errorOccurred.connect(self._err)
        self.p.start(python_exe(), args)

    def _err(self, e):
        if e == QProcess.FailedToStart and not self.cancelled:
            self.failed.emit(tr('No se pudo iniciar el motor de descargas.'))
            self.deleteLater()

    def _end(self, *_):
        if not self.cancelled:
            out = bytes(self.p.readAllStandardOutput()).decode("utf-8", "replace")
            err = bytes(self.p.readAllStandardError()).decode("utf-8", "replace")
            try:
                data = json.loads(out)
                if not data:
                    raise ValueError
            except ValueError:
                self.failed.emit(friendly(err))
                avisa_fallo("Leer el enlace", err, self.url)
            else:
                self.done.emit(data)
        self.deleteLater()

    def _late(self):
        if not self.cancelled and self.p.state() != QProcess.NotRunning:
            self.cancel()
            self.failed.emit(tr('El sitio tarda demasiado en responder. Inténtalo otra vez en un rato.'))

    def cancel(self):
        self.cancelled = True
        self.clock.stop()
        kill_tree(self.p)


def probe_timeout(target):
    """Segundos de margen para leer un enlace: las listas y canales grandes tardan más."""
    return 300 if is_list(target) else 90


# ---------- actualización del motor (yt-dlp) ----------
ENGINE_EVERY = 24 * 3600     # cada cuánto se busca un yt-dlp nuevo
ENGINE_RETRY = 3600          # tras un fallo (sin conexión, etc.), cuándo se vuelve a intentar
ENGINE_MAX = 10 * 60         # si pip tarda más que esto (red colgada), se corta: la cola no puede quedarse parada


class EngineUpdate(QObject):
    """Instala la última versión de yt-dlp con pip, en segundo plano."""
    done = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ended = False
        self.clock = QTimer(self, singleShot=True, interval=ENGINE_MAX * 1000, timeout=self._late)
        self.clock.start()
        self.p = QProcess(self)
        self.p.setProcessEnvironment(env())
        self.p.finished.connect(lambda code, _s: self._end(code == 0))
        self.p.errorOccurred.connect(lambda e: self._end(False) if e == QProcess.FailedToStart else None)
        self.p.start(python_exe(), ["-m", "pip", "install", "--no-input", "--disable-pip-version-check",
                                    "--timeout", "30", "-U", "yt-dlp[default]"])

    def _end(self, ok):
        self.clock.stop()
        if not self.ended:
            self.ended = True
            self.done.emit(ok)

    def _late(self):
        if not self.ended:
            self.p.blockSignals(True)
            kill_tree(self.p)
            self._end(False)

    def cancel(self):
        self.ended = True
        self.clock.stop()
        self.p.blockSignals(True)
        kill_tree(self.p, wait=True)


# ---------- caché de enlaces ya leídos ----------
CACHE = DATA / "cache"
KEEP = ("_type", "id", "title", "channel", "uploader", "duration", "thumbnail", "is_live", "webpage_url", "original_url", "url", "extractor_key", "view_count")


def _slim(d):
    """Solo lo que se enseña: fuera direcciones temporales, cabeceras y cookies."""
    o = {k: d[k] for k in KEEP if d.get(k) is not None}
    if d.get("_type") != "playlist" and d.get("formats"):
        o.pop("url", None)
    if d.get("thumbnails"):
        o["thumbnails"] = [{"url": t["url"]} for t in d["thumbnails"][-1:] if t.get("url")]
    if "entries" in d:
        o["entries"] = [_slim(e) for e in d["entries"] or [] if e]
    return o


def _cache_file(s, target):
    return CACHE / (hashlib.sha1(f"{s['cookies']}|{target}".encode()).hexdigest() + ".json")


def cache_get(s, target):
    f = _cache_file(s, target)
    try:
        d = json.loads(f.read_text("utf-8"))
        age = time.time() - f.stat().st_mtime
    except (OSError, ValueError):
        return None
    return d if age < (600 if d.get("_type") == "playlist" else 6 * 3600) else None


def cache_put(s, target, d):
    if d.get("is_live"):
        return
    try:
        CACHE.mkdir(exist_ok=True)
        _cache_file(s, target).write_text(json.dumps(_slim(d), ensure_ascii=False), "utf-8")
    except OSError:
        pass


class Cached(QObject):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, d, parent):
        super().__init__(parent)
        self.off = False
        QTimer.singleShot(0, lambda: None if self.off else self.done.emit(d))

    def cancel(self):
        self.off = True


def look(s, target, parent):
    """Lee un enlace, o lo saca de la caché si se leyó hace poco."""
    d = cache_get(s, target)
    if d:
        return Cached(d, parent)
    j = JsonJob(probe_args(s, target), parent, probe_timeout(target))
    j.done.connect(lambda d: cache_put(s, target, d))
    return j


def folder_size(p):
    files = [f for f in p.rglob("*") if f.is_file()] if p.exists() else []
    return len(files), sum(f.stat().st_size for f in files)


def leftovers(store, s):
    """Trozos de descargas que ya no están en la lista, solo en la carpeta de Atrapa y con su forma de nombrar."""
    busy = [Path(i["file"]).stem for i in store.q("select file from items where status<>'lista' and file<>''")]
    root, out = Path(s["folder"]), []
    for f in root.rglob("*") if root.exists() else ():
        if re.search(r"\[[^\]]+\].*\.(part|ytdl|part-Frag\d+(\.part)?)$", f.name) and f.is_file() and not any(f.name.startswith(b) for b in busy):
            out.append(f)
    return out


class Manager(QObject):
    changed = Signal(int)     # cambió el estado
    progress = Signal(int)    # solo avance
    finished = Signal(int)
    listed = Signal()         # se añadieron o quitaron elementos
    engine_busy = Signal(bool)          # empieza (True) o termina (False) la actualización del motor
    engine_done = Signal(bool, bool)    # bien o mal, y si la pidió el usuario

    def __init__(self, store, settings):
        super().__init__()
        self.store, self.s = store, settings
        self.live = {}        # id -> estado en memoria
        self.mobile = False   # conexión de datos móviles o de uso medido
        self.was_quiet = quiet_now(settings)
        self.timer = QTimer(self, interval=5000, timeout=self.pump)
        self.timer.start()
        self.engine, self.engine_failed = None, 0
        self.engine_timer = QTimer(self, interval=15 * 60 * 1000, timeout=self.update_engine)
        self.engine_timer.start()
        QTimer.singleShot(45000, self.update_engine)   # al poco de abrir, sin estorbar al arranque

    def add(self, entries, options, start_at=0, hold=False):
        # Todo de una vez: guardar cientos de vídeos uno a uno era lento.
        status, opts, now = "pausada" if hold else "programada" if start_at else "espera", json.dumps(options), time.time()
        self.store.add_many([dict(url=e["url"], title=e.get("title") or e["url"], channel=e.get("channel") or "",
                                  duration=e.get("duration") or 0, thumb=e.get("thumb") or "", options=opts,
                                  status=status, start_at=start_at, created=now) for e in entries])
        self.listed.emit()
        self.pump()

    def pump(self):
        now = time.time()
        if quiet_now(self.s) != self.was_quiet:      # entra o sale el horario: se reanudan con el nuevo límite
            self.was_quiet = not self.was_quiet
            self.requeue()
        for it in self.store.q("select id from items where status='programada' and start_at<=?", now):
            self.set(it["id"], "espera")
        if self.engine:                               # mientras se cambia el motor no arranca nada
            return
        free = 0 if self.s["mobile_block"] and self.mobile else self.s["concurrent"] - len(self.live)
        if free > 0:
            share = self.share()
            rate = rate_kb(self.s, share)
            for it in self.store.q("select * from items where status='espera' order by id limit ?", free + len(self.live)):
                if it["id"] not in self.live and free > 0:     # una que se está cerrando aún sigue en live
                    self._start(it, rate)
                    free -= 1
            # Si ahora bajan más a la vez, las que ya iban con más velocidad de la que les toca vuelven a empezar
            # con su parte (siguen donde estaban), para no pasar del límite general.
            fast = [st for st in self.live.values() if not st["stop"] and rate and st["rate"] and st["rate"] > rate * 1.2]
            for st in fast:
                st["stop"] = "cola"
            kill_many([st["proc"] for st in fast])

    def share(self):
        """Cuántas descargas van a ir a la vez: las activas más las que esperan, sin pasar de las simultáneas."""
        waiting = self.store.q("select count(*) n from items where status='espera'")[0]["n"]
        return max(1, min(self.s["concurrent"], len(self.live) + waiting))

    def set(self, id_, status, **kw):
        self.store.update(id_, status=status, **kw)
        self.changed.emit(id_)

    def _start(self, it, rate=None):
        p = QProcess(self)
        p.setProcessEnvironment(env())
        st = self.live[it["id"]] = dict(proc=p, buf=b"", err="", file="", pct=it["progress"] or 0, speed=0, eta=0,
                                        stage=tr('Conectando'), stop=None, audio=json.loads(it["options"])["mode"] == "audio",
                                        rate=rate_kb(self.s) if rate is None else rate)
        p.readyReadStandardOutput.connect(lambda i=it["id"]: self._read(i))
        p.readyReadStandardError.connect(lambda i=it["id"]: self._readerr(i))
        p.finished.connect(lambda code, _s, i=it["id"]: self._end(i, code))
        p.errorOccurred.connect(lambda e, i=it["id"]: self._end(i, -1) if e == QProcess.FailedToStart else None)
        st["proc"].start(python_exe(), download_args(self.s, it, st["rate"]))
        self.set(it["id"], "activa", error="")

    def _readerr(self, i):
        st = self.live.get(i)
        if st:
            st["err"] = (st["err"] + bytes(st["proc"].readAllStandardError()).decode("utf-8", "replace"))[-8000:]

    def _read(self, i):
        st = self.live.get(i)
        if not st:
            return
        st["buf"] += bytes(st["proc"].readAllStandardOutput())
        *lines, st["buf"] = st["buf"].split(b"\n")
        for raw in lines:
            self._line(i, st, raw.decode("utf-8", "replace").strip())
        self.progress.emit(i)

    def _line(self, i, st, l):
        if l.startswith("@@P|"):
            f = l.split("|")
            num = lambda x: float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else 0
            got, tot = num(f[1]), num(f[2]) or num(f[3])
            pct = 100 * got / tot if tot else 0
            if not st["audio"]:                      # vídeo y audio llegan por separado
                if f[7] == "none":
                    pct *= .9
                elif f[6] == "none":
                    pct = 90 + pct * .1
            st["pct"] = min(99.5, max(st["pct"], pct))
            st["speed"], st["eta"], st["stage"] = num(f[4]), num(f[5]), tr('Descargando')
            if not rate_kb(self.s):
                st["top"] = max(st.get("top", 0), st["speed"])
        elif l.startswith("@@S|"):
            st["stage"], st["speed"], st["eta"] = tr('Preparando el archivo'), 0, 0
        elif l.startswith("@@I|"):
            try:
                d = json.loads(l[4:])
            except ValueError:
                return
            new = dict(title=d.get("title"), duration=d.get("duration"), thumb=d.get("thumbnail"), channel=d.get("channel") or d.get("uploader"),
                       detail=f"{min(d['height'], d.get('width') or d['height'])}p" if d.get("height") and not st["audio"] else "")
            self.store.update(i, **{k: v for k, v in new.items() if v})
        elif l.startswith("@@N|"):
            self.store.update(i, file=l[4:])
        elif l.startswith("@@F|"):
            st["file"] = l[4:]

    def _end(self, i, code):
        if i not in self.live:
            return
        self._read(i)
        self._readerr(i)
        st = self.live.pop(i)
        st["proc"].deleteLater()
        if st["stop"] == "borrar":
            self._drop(i)
        elif st["stop"] == "cola":
            self.set(i, "espera", progress=st["pct"])
        elif st["stop"] == "pausa":
            self.set(i, "pausada", progress=st["pct"])
        elif st["file"] and Path(st["file"]).exists():
            if st.get("top"):
                self.s.put("speed_seen", int(st["top"] / 1024))
            self.set(i, "lista", progress=100, file=st["file"], size=Path(st["file"]).stat().st_size, error="")
            self.finished.emit(i)
        else:
            self.set(i, "error", progress=st["pct"], error=friendly(st["err"]))
            self.finished.emit(i)
            it = self.store.item(i)
            avisa_fallo("Descarga", st["err"], it["url"] if it else "")
        self.pump()

    def requeue(self):
        for st in self.live.values():
            st["stop"] = st["stop"] or "cola"
        kill_many([st["proc"] for st in self.live.values()])

    def set_mobile(self, on):
        self.mobile = on
        if on and self.s["mobile_block"]:
            self.requeue()
        self.pump()

    def pause(self, i):
        if i in self.live:
            if self.live[i]["stop"] != "borrar":
                self.live[i]["stop"] = "pausa"
            kill_tree(self.live[i]["proc"])
        else:
            self.set(i, "pausada")

    def resume(self, i):
        if i in self.live:                  # se estaba pausando: al cerrarse vuelve a la cola
            if self.live[i]["stop"] in ("pausa", "cola"):
                self.live[i]["stop"] = "cola"
            return
        self.set(i, "espera", start_at=0)
        self.pump()

    def remove(self, i):
        self.remove_many([i])

    def remove_many(self, ids):
        """Quita varias de golpe: la lista se vuelve a pintar una sola vez."""
        stopping = []
        for i in ids:
            if i in self.live:
                self.live[i]["stop"] = "borrar"
                stopping.append(self.live[i]["proc"])
        kill_many(stopping)
        rest = [i for i in ids if i not in self.live]
        for i in rest:
            self._drop(i, quiet=True)
        if rest:
            self.listed.emit()

    def _drop(self, i, quiet=False):
        """Quita el elemento y los restos a medio bajar; nunca un archivo terminado."""
        it = self.store.item(i)
        if it and it["status"] != "lista" and it["file"]:
            f = Path(it["file"])
            try:
                for p in list(f.parent.iterdir()):
                    rest = p.name[len(f.stem):]
                    if p.name.startswith(f.stem) and re.fullmatch(r"(\.f[\w-]+)?\.\w+(\.part(-Frag\d+)?(\.part)?|\.ytdl)|\.f[\w-]+\.\w+", rest):
                        p.unlink()
            except OSError:
                pass
        self.store.run("delete from items where id=?", i)
        if not quiet:
            self.listed.emit()

    def pause_all(self):
        # Primero las que esperan, para que no arranquen al liberar hueco. Todo en una orden y un repintado.
        self.store.run("update items set status='pausada' where status='espera'")
        for st in self.live.values():
            if st["stop"] != "borrar":
                st["stop"] = "pausa"
        kill_many([st["proc"] for st in self.live.values()])
        self.listed.emit()

    def resume_all(self):
        self.store.run("update items set status='espera', start_at=0 where status in ('pausada','error')")
        for st in self.live.values():
            if st["stop"] == "pausa":
                st["stop"] = "cola"
        self.listed.emit()
        self.pump()

    def update_engine(self, manual=False):
        """Pone al día yt-dlp. Solo con la cola parada; si no, se intenta en la siguiente vuelta.
        Devuelve True si ha empezado."""
        now = time.time()
        if self.engine or self.live:
            return False
        if not manual and (not self.s["motor_auto"] or now - self.s["motor_checked"] < ENGINE_EVERY
                           or now - self.engine_failed < ENGINE_RETRY or self.s["mobile_block"] and self.mobile):
            return False
        self.engine = EngineUpdate(self)
        self.engine.done.connect(lambda ok: self._engine_end(ok, manual))
        self.engine_busy.emit(True)
        return True

    def _engine_end(self, ok, manual):
        self.engine.deleteLater()
        self.engine = None
        if ok:
            self.s.put("motor_checked", time.time())
        else:
            self.engine_failed = time.time()
        self.engine_busy.emit(False)
        self.engine_done.emit(ok, manual)
        self.pump()

    def shutdown(self):
        self.timer.stop()
        self.engine_timer.stop()
        if self.engine:
            # Cortar pip a medias puede dejar yt-dlp roto: se espera a que acabe (suele tardar segundos).
            self.engine.p.blockSignals(True)
            if not self.engine.p.waitForFinished(90000):
                self.engine.cancel()
        self.store.run("update items set status='pausada' where status='activa'")
        for st in self.live.values():
            st["proc"].blockSignals(True)
        kill_many([st["proc"] for st in self.live.values()], wait=True)


# ---------- Estudio (ffmpeg) ----------
PRESETS = {
    "MP4 compatible (H.264)": ("mp4", "v"), "MKV (H.264)": ("mkv", "v"), "WebM (VP9)": ("webm", "v"),
    "GIF animado": ("gif", "g"), "MP3 320 kbps": ("mp3", "a"), "M4A (AAC)": ("m4a", "a"),
    "WAV sin pérdida": ("wav", "a"), "FLAC sin pérdida": ("flac", "a"),
    "Cambiar a MP4 sin recodificar": ("mp4", "c"),
}


def unique(path):
    path, n = Path(path), 2
    out = path
    while out.exists():
        out = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return out


def convert_args(src, dst, preset, start=None, end=None, height=0, quality=23, volume=100,
                 normalize_=False, mute=False, rotate=0, speed=1.0):
    ext, kind = PRESETS[preset]
    a = ["-hide_banner", "-nostdin", "-n", "-progress", "pipe:1", "-nostats"]
    if start:
        a += ["-ss", str(start)]
    if end is not None:
        a += ["-t", str(end - (start or 0))]
    a += ["-i", str(src)]
    vf, af = [], []
    if rotate:
        vf += {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}[rotate]
    if height:
        vf.append(f"scale=-2:'min({height},ih)'")
    if speed != 1:
        vf.append(f"setpts=PTS/{speed}")
        af.append(f"atempo={speed}")
    if volume != 100:
        af.append(f"volume={volume / 100}")
    if normalize_:
        af.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    if kind == "c":
        return a + ["-map", "0:v?", "-map", "0:a?", "-c", "copy", "-movflags", "+faststart", str(dst)]
    if kind == "g":
        vf = [f for f in vf if not f.startswith("scale")] + ["fps=12", f"scale=-2:'min({height or 360},ih)':flags=lanczos",
                                                           "split[a][b];[a]palettegen[p];[b][p]paletteuse"]
        return a + ["-vf", ",".join(vf), "-an", str(dst)]
    if kind == "v":
        # H.264 necesita dimensiones pares.
        vf.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")
        a += ["-map", "0:v:0", "-map", "0:a:0?", "-vf", ",".join(vf)]
        if ext == "webm":
            a += ["-c:v", "libvpx-vp9", "-crf", str(quality + 9), "-b:v", "0", "-row-mt", "1", "-cpu-used", "4", "-c:a", "libopus"]
        else:
            a += ["-c:v", "libx264", "-preset", "medium", "-crf", str(quality), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"]
        if ext == "mp4":
            a += ["-movflags", "+faststart"]
        if mute:
            return a + ["-an", str(dst)]
    else:
        a += ["-vn", "-c:a"] + {"mp3": ["libmp3lame", "-b:a", "320k"], "m4a": ["aac", "-b:a", "256k"],
                                "wav": ["pcm_s16le"], "flac": ["flac"]}[ext]
    if af:
        a += ["-af", ",".join(af)]
    return a + [str(dst)]


def ffmpeg_error(err):
    """La línea que explica el fallo. ffmpeg acaba con "Conversion failed!", que no dice nada."""
    lines = [re.sub(r"^\[[^\]]*\]\s*", "", l.strip()) for l in err.splitlines()]
    vague = ("conversion failed", "error while filtering", "nothing was written", "exiting normally")
    useful = [l for l in lines if l and not l.lower().startswith(vague)]
    picked = [l for l in useful if re.search(r"error|invalid|failed|not |unable|cannot|could not|no such", l, re.I)]
    if not (picked or useful):
        return tr('Error desconocido')
    return trf('No se pudo convertir: {0}', (picked or useful)[-1])[:300]


def ffmpeg_log(args, err):
    """Guarda la salida completa de ffmpeg en errores.log para el informe de Ajustes."""
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "errores.log", "a", encoding="utf-8") as f:
            f.write(f"\n--- Estudio {time.strftime('%Y-%m-%d %H:%M:%S')} ---\nffmpeg {' '.join(map(str, args))}\n{err[-6000:]}\n")
    except OSError:
        pass


class Converter(QObject):
    progress = Signal(int, float)
    done = Signal(int, str, str)   # fila, archivo, error
    idle = Signal()

    def __init__(self):
        super().__init__()
        self.queue, self.p, self.cur = [], None, None

    def add(self, row, args, dst, length=None, speed=1.0):
        self.queue.append((row, args, str(dst), length, speed))
        self._next()

    def _next(self):
        if self.p:
            return
        if not self.queue:
            self.idle.emit()
            return
        row, args, dst, length, speed = self.cur = self.queue.pop(0)
        self.err, self.length, self.stopped = "", length, False
        ff = tool("ffmpeg")
        if not ff:
            self.done.emit(row, "", tr('No encuentro ffmpeg. Vuelve a ejecutar el instalador.'))
            return self._next()
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        self.p = QProcess(self)
        self.p.readyReadStandardError.connect(self._e)
        self.p.readyReadStandardOutput.connect(self._o)
        self.p.finished.connect(self._end)
        self.p.start(ff, args)

    def _e(self):
        self.err = (self.err + bytes(self.p.readAllStandardError()).decode("utf-8", "replace"))[-20000:]
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", self.err)
        if m and not self.length:
            self.length = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])

    def _o(self):
        m = re.findall(rb"out_time_us=(\d+)", bytes(self.p.readAllStandardOutput()))
        if m and self.length:
            self.progress.emit(self.cur[0], min(99, int(m[-1]) / 1e4 / (self.length / self.cur[4])))

    def _end(self, code, _s):
        self._e()
        row, _a, dst, *_ = self.cur
        self.p.deleteLater()
        self.p = None
        if code == 0 and not self.stopped and Path(dst).exists():
            self.done.emit(row, dst, "")
        else:
            Path(dst).unlink(missing_ok=True)
            if self.stopped:
                self.done.emit(row, "", tr('Cancelado'))
            else:
                ffmpeg_log(self.cur[1], self.err)
                self.done.emit(row, "", ffmpeg_error(self.err))
                avisa_fallo("Estudio", ffmpeg_error(self.err))
        self._next()

    def stop(self):
        for row, *_ in self.queue:
            self.done.emit(row, "", tr('Cancelado'))
        self.queue.clear()
        if self.p:
            self.stopped = True
            kill_tree(self.p)
