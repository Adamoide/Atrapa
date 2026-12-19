import os, shutil, subprocess, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
# La misma carpeta que core.DATA, para poder anotar errores aunque core no llegue a cargarse.
DATA = Path(os.environ.get("ATRAPA_DATA") or (Path(os.environ.get("APPDATA", Path.home() / ".config")) / "Atrapa"))


def note(write):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "errores.log", "a", encoding="utf-8") as f:
            write(f)
    except OSError:
        pass


def log(*exc):
    note(lambda f: traceback.print_exception(*exc, file=f))


def restore():
    """Si la versión recién instalada no arranca, vuelve a la anterior que guardó el actualizador."""
    cur, old, bad = ROOT / "atrapa", ROOT / "atrapa.anterior", ROOT / "atrapa.fallida"
    if not old.is_dir():
        return False
    try:
        shutil.rmtree(bad, ignore_errors=True)
        if cur.exists():
            cur.rename(bad)
        try:
            old.rename(cur)
        except OSError:
            if bad.exists() and not cur.exists():
                bad.rename(cur)               # mejor la versión fallida que ninguna
            raise
    except OSError:
        log(*sys.exc_info())
        return False
    note(lambda f: f.write("La versión nueva no arrancó: se ha vuelto a la anterior (la fallida queda en atrapa.fallida).\n"))
    return True


sys.excepthook = log
if os.environ.pop("ATRAPA_RECUPERADA", None):
    time.sleep(2)                     # deja cerrarse del todo al proceso que falló, que aún podía tener Atrapa "abierto"
try:
    from atrapa.ui import main
    code = main()
except Exception:
    log(*sys.exc_info())
    if not restore():
        sys.exit(1)
    # Se abre la versión recuperada en un proceso limpio. Ya no hay atrapa.anterior, así que no puede repetirse.
    args = [a for a in sys.argv[1:] if a != "--actualizado"]
    subprocess.Popen([sys.executable, "-s", str(ROOT / "Atrapa.pyw"), *args], cwd=str(Path.home()),
                     env={**os.environ, "ATRAPA_RECUPERADA": "1"})
    code = 0
sys.exit(code)
