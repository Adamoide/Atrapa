"""Idioma de la interfaz. Los textos del programa están escritos en español;
en otro idioma se buscan en su diccionario (si falta alguno, se queda en español)."""
import json, os
from pathlib import Path

# Para añadir un idioma: un archivo como ingles.py con su diccionario TEXTOS, y una línea aquí y en _load.
LANGS = [("auto", "Automático (el de Windows)"), ("es", "Español"), ("en", "English")]


def _wanted():
    data = Path(os.environ.get("ATRAPA_DATA") or (Path(os.environ.get("APPDATA", Path.home() / ".config")) / "Atrapa"))
    try:
        saved = json.loads((data / "ajustes.json").read_text("utf-8"))
    except (OSError, ValueError):
        saved = None                       # primera vez: se sigue al idioma de Windows
    if isinstance(saved, dict):
        want = saved.get("idioma", "es")   # quien ya usaba Atrapa lo tenía en español
        if want in ("es", "en"):
            return want
    return system()


def system():
    from PySide6.QtCore import QLocale
    lang = QLocale.system().language()
    return "es" if lang in (QLocale.Spanish, QLocale.Catalan, QLocale.Galician, QLocale.Basque) else "en"


def _load(lang):
    if lang == "en":
        from .ingles import TEXTOS
        return TEXTOS
    return {}


LANG = _wanted()
_TEXTOS = _load(LANG)


def tr(text):
    return _TEXTOS.get(text, text)


def trf(text, *args):
    return tr(text).format(*args)
