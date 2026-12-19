import sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atrapa import core

def log(*exc):
    with open(core.DATA / "errores.log", "a", encoding="utf-8") as f:
        traceback.print_exception(*exc, file=f)
sys.excepthook = log
from atrapa.ui import main
sys.exit(main())
