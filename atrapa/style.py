from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from .idioma import tr

THEMES = {
    "oscuro": dict(bg="#101314", panel="#191E20", side="#0B0D0E", text="#ECF0F0", dim="#98A4A6", line="#2B3336",
                   field="#13181A", hover="#242B2E", bad="#FF8A7A", good="#5FD39A"),
    "claro": dict(bg="#F1F3F3", panel="#FFFFFF", side="#E5E9E9", text="#161B1C", dim="#586568", line="#CFD7D8",
                  field="#FFFFFF", hover="#E9EEEE", bad="#B3301F", good="#16794A"),
}
# nombre, color, al pasar el ratón, texto encima
ACCENTS = {
    "mango": (tr('Mango'), "#F0A53A", "#FFBA57", "#231500"), "turquesa": (tr('Turquesa'), "#2EC4B6", "#4FDACD", "#00211E"),
    "azul": (tr('Azul'), "#4C8DFF", "#6FA4FF", "#00102E"), "violeta": (tr('Violeta'), "#A884FF", "#BDA1FF", "#180040"),
    "coral": (tr('Coral'), "#FF7A66", "#FF9685", "#300700"),
}


def colors(theme, accent):
    c = dict(THEMES[theme] if theme in THEMES else THEMES["oscuro"])
    _n, c["accent"], c["accenth"], c["onaccent"] = ACCENTS.get(accent, ACCENTS["mango"])
    a, p = QColor(c["accent"]), QColor(c["panel"])
    c["sel"] = QColor(*(int(p_ + (a_ - p_) * .2) for a_, p_ in zip(a.getRgb()[:3], p.getRgb()[:3]))).name()
    return c


ICONS = {
    "inicio": '<path d="M12 3v11m-4.5-4.5L12 14l4.5-4.5M4 17v3h16v-3"/>',
    "descargas": '<path d="M4 6h16M4 12h16M4 18h9"/>',
    "biblioteca": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m10 9 5 3-5 3z"/>',
    "estudio": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.5 8 20 19M8.5 16 20 5"/>',
    "siguiendo": '<path d="M6 9a6 6 0 0 1 12 0c0 6 2 7 2 7H4s2-1 2-7M10 20h4"/>',
    "navegador": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    "video": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m10 9 5 3-5 3z"/>',
    "audio": '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
    "sol": '<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/>',
    "luna": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5"/>',
    "play": '<path d="m8 5 11 7-11 7z"/>', "pausa": '<path d="M8 5v14M16 5v14"/>',
    "repetir": '<path d="M4 12a8 8 0 1 0 3-6.2M4 4v5h5"/>', "carpeta": '<path d="M3 6h6l2 2h10v11H3z"/>',
    "mas": '<path d="M12 5v.01M12 12v.01M12 19v.01" stroke-width="3"/>', "hecho": '<path d="m5 12 5 5 9-10"/>',
    "cerrar": '<path d="m6 6 12 12M18 6 6 18"/>', "copiados": '<rect x="5" y="5" width="14" height="16" rx="2"/><path d="M9 3h6v4H9z"/>',
    "lotes": '<path d="m12 3 9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/>', "opciones": '<path d="M4 7h16M7 12h10M10 17h4"/>',
    "bajar": '<path d="M12 4v11m-5-5 5 5 5-5M5 20h14"/>', "volver": '<path d="M20 12H4m6-6-6 6 6 6"/>',
    "reloj": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M5 3 2 6m17-3 3 3"/>',
    "wifi": '<path d="M3 9a13 13 0 0 1 18 0M6.5 12.5a8 8 0 0 1 11 0M10 16a3 3 0 0 1 4 0M12 19v.01"/>',
    "partes": '<path d="M4 18 9 12l4 3 7-9M15 6h5v5"/>', "rapido": '<path d="M4 18a9 9 0 1 1 16 0M12 14l4-5"/>',
    "llave": '<circle cx="8" cy="12" r="4"/><path d="M12 12h9v3m-4-3v3"/>', "girar": '<path d="M5 9a8 8 0 0 1 14-1m0 7a8 8 0 0 1-14 1M19 4v4h-4M5 20v-4h4"/>',
    "galleta": '<path d="M12 3a9 9 0 1 0 9 9 4 4 0 0 1-5-4 4 4 0 0 1-4-5"/><path d="M9 11v.01M13 15v.01M8 15.5v.01"/>',
    "disco": '<rect x="4" y="5" width="16" height="6" rx="1.5"/><rect x="4" y="13" width="16" height="6" rx="1.5"/><path d="M8 8v.01M8 16v.01"/>',
    "borrar": '<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>', "subir": '<path d="M12 15V4M7 9l5-5 5 5M5 20h14"/>',
    "escudo": '<path d="M12 3 5 6v6c0 5 3 7.5 7 9 4-1.5 7-4 7-9V6z"/>', "candado": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "prohibido": '<circle cx="12" cy="12" r="8.5"/><path d="m6 6 12 12"/>', "ventana": '<rect x="4" y="5" width="16" height="14" rx="2"/><path d="M4 9h16"/>',
    "radar": '<circle cx="12" cy="12" r="3"/><path d="M6 6a8.5 8.5 0 0 0 0 12M18 6a8.5 8.5 0 0 1 0 12"/>',
    "estrella": '<path d="m12 4 2.5 5 5.5.8-4 3.9 1 5.5-5-2.7-5 2.7 1-5.5-4-3.9 5.5-.8z"/>',
    "rayo": '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>', "cascos": '<path d="M4 15v-2a8 8 0 0 1 16 0v2M4 14h3v6H5a1 1 0 0 1-1-1zm16 0h-3v6h2a1 1 0 0 0 1-1z"/>',
    "encender": '<path d="M12 4v8M7 7a7 7 0 1 0 10 0"/>', "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>',
    "persona": '<circle cx="12" cy="8" r="4"/><path d="M4 20a8 8 0 0 1 16 0"/>', "color": '<path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11"/>',
    "texto": '<path d="M5 6h14M12 6v13"/>', "grafica": '<path d="M5 20V11m5 9V5m5 15v-7m5 7V8"/>',
    "buscar": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5"/>',
    "adelante": '<path d="M4 12h16m-6-6 6 6-6 6"/>', "casa": '<path d="M4 11.5 12 4.5l8 7M6.5 9.5V19.5h11V9.5"/>',
    "ajustes": '<path d="M4 7h10m4 0h2M4 17h2m4 0h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
}
# Marca propia: una red que recoge una flecha de descarga.
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="15" fill="#12352F"/>'
        '<path d="M32 11v25M21 26l11 11 11-11" fill="none" stroke="#E9A23B" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M11 33c2 13 10 20 21 20s19-7 21-20" fill="none" stroke="#EEF2F0" stroke-width="6" stroke-linecap="round"/></svg>')


def pix(svg, size):
    p = QPixmap(size, size)
    p.fill(Qt.transparent)
    q = QPainter(p)
    QSvgRenderer(QByteArray(svg.encode())).render(q)
    q.end()
    return p


def _svg(name, color):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


_cache = {}


def icon(name, color="#EEF2F0", on=None):
    key = name, color, on
    if key not in _cache:
        i = QIcon(pix(_svg(name, color), 64))
        if on:
            i.addPixmap(pix(_svg(name, on), 64), QIcon.Normal, QIcon.On)
        _cache[key] = i
    return _cache[key]


def logo():
    i = QIcon()
    for s in (16, 32, 48, 64, 128, 256):
        i.addPixmap(pix(LOGO, s))
    return i


def qss(theme, accent, folder):
    c = colors(theme, accent)
    # Qt solo admite flechas y marcas desde archivo.
    folder.mkdir(parents=True, exist_ok=True)
    for name, color, path in (("abajo", c["dim"], "m6 9 6 6 6-6"), ("arriba", c["dim"], "m6 15 6-6 6 6"), ("marca", c["onaccent"], "m5 12 5 5 9-10")):
        f = folder / f"{name}-{theme}-{accent}.svg"
        f.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.8" '
                     f'stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>', "utf-8")
        c[name] = f.as_posix()
    return """
* { font-family: "Segoe UI Variable Text","Segoe UI","Noto Sans","DejaVu Sans"; font-size: 14px; color: %(text)s; }
QMainWindow, QDialog, QStackedWidget > QWidget, QScrollArea, #scroll { background: %(bg)s; border: none; }
QLabel { background: transparent; }
#side { background: %(side)s; }
#side QPushButton { color: %(dim)s; background: transparent; border: 1px solid transparent; text-align: left; padding: 11px 12px; border-radius: 9px; font-weight: 600; }
#side QPushButton:hover { background: %(hover)s; color: %(text)s; }
#side QPushButton:checked { background: %(sel)s; color: %(text)s; }
#side QPushButton:focus { border-color: %(accent)s; }
#side QPushButton#update { background: %(accent)s; color: %(onaccent)s; }
#side QPushButton#update:hover { background: %(accenth)s; }
#side QPushButton[compact="true"] { text-align: center; padding: 11px 0; }
#brand { font-size: 21px; font-weight: 700; }
#urlbox { background: %(field)s; border: 1px solid %(line)s; border-radius: 10px; }
#urlbox QLineEdit { border: none; background: transparent; font-size: 16px; padding: 0; }
#go { background: %(accent)s; color: %(onaccent)s; border: none; border-radius: 10px; font-size: 16px; font-weight: 700; }
#go:hover { background: %(accenth)s; } #go:focus { border: 2px solid %(text)s; }
QToolButton { background: %(panel)s; border: 1px solid %(line)s; border-radius: 10px; padding: 5px 10px; font-size: 12px; font-weight: 600; }
QToolButton:hover, QToolButton:checked { background: %(hover)s; } QToolButton:focus { border-color: %(accent)s; }
QToolButton::menu-indicator, QPushButton::menu-indicator { image: none; }
#flat { border: none; background: transparent; }
#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; color: %(dim)s; padding: 9px 2px; margin-right: 18px; font-weight: 600; }
#tab:hover { color: %(text)s; } #tab:checked { color: %(text)s; border-bottom-color: %(accent)s; } #tab:focus { color: %(accent)s; }
#popup { background: %(panel)s; border: 1px solid %(line)s; border-radius: 14px; }
#tag { background: %(sel)s; border-radius: 5px; padding: 2px 8px; font-size: 12px; font-weight: 600; }
#setnav { background: transparent; border: 1px solid transparent; text-align: left; padding: 9px 12px; border-radius: 9px; color: %(dim)s; font-weight: 600; }
#setnav:hover { background: %(hover)s; } #setnav:checked { background: %(sel)s; color: %(text)s; } #setnav:focus { border-color: %(accent)s; }
#danger { color: %(bad)s; border: none; background: transparent; font-weight: 600; } #danger:hover { background: %(hover)s; }
#notice { background: %(sel)s; border-radius: 8px; }
#picked { background: %(sel)s; border-radius: 8px; }
QListView { background: transparent; border: none; outline: 0; }
#h1 { font-size: 24px; font-weight: 700; }
#h3 { font-weight: 600; }
#h2 { font-size: 16px; font-weight: 600; }
#dim { color: %(dim)s; } #bad { color: %(bad)s; } #good { color: %(good)s; }
#card { background: %(panel)s; border: 1px solid %(line)s; border-radius: 10px; }
QPushButton { background: %(panel)s; border: 1px solid %(line)s; border-radius: 7px; padding: 7px 14px; }
QPushButton:hover { background: %(hover)s; }
QPushButton:focus { border-color: %(accent)s; }
QPushButton:disabled { color: %(dim)s; }
QPushButton#main { background: %(accent)s; color: %(onaccent)s; border-color: %(accent)s; font-weight: 600; }
QPushButton#main:hover { background: %(accenth)s; }
QPushButton#main:disabled { background: %(line)s; border-color: %(line)s; color: %(dim)s; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDateTimeEdit, QDoubleSpinBox { background: %(field)s; border: 1px solid %(line)s; border-radius: 7px;
  padding: 6px 9px; selection-background-color: %(accent)s; selection-color: %(onaccent)s; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: %(accent)s; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url("%(abajo)s"); width: 13px; height: 13px; }
QDateTimeEdit::drop-down { border: none; width: 24px; } QDateTimeEdit::down-arrow { image: url("%(abajo)s"); width: 13px; height: 13px; }
QSpinBox::up-button, QSpinBox::down-button { border: none; background: transparent; width: 20px; }
QSpinBox::up-arrow { image: url("%(arriba)s"); width: 11px; height: 11px; } QSpinBox::down-arrow { image: url("%(abajo)s"); width: 11px; height: 11px; }
QCheckBox::indicator, QTreeWidget::indicator { width: 15px; height: 15px; border: 1px solid %(dim)s; border-radius: 4px; background: %(field)s; }
QCheckBox::indicator:checked, QTreeWidget::indicator:checked { background: %(accent)s; border-color: %(accent)s; image: url("%(marca)s"); }
QCheckBox::indicator:focus { border-color: %(accent)s; } QCheckBox:disabled { color: %(dim)s; }
QComboBox:disabled, QSpinBox:disabled { color: %(dim)s; background: %(bg)s; }
#thumb { background: %(hover)s; border-radius: 4px; }
QComboBox QAbstractItemView, QMenu { background: %(panel)s; border: 1px solid %(line)s; selection-background-color: %(sel)s; selection-color: %(text)s; }
QMenu::item { padding: 7px 22px; } QMenu::item:selected { background: %(sel)s; }
QTreeWidget { background: %(panel)s; border: 1px solid %(line)s; border-radius: 10px; alternate-background-color: %(panel)s; outline: 0; }
QTreeWidget::item { padding: 7px 4px; border-bottom: 1px solid %(line)s; }
QTreeWidget::item:selected { background: %(sel)s; color: %(text)s; }
QHeaderView::section { background: %(panel)s; color: %(dim)s; border: none; border-bottom: 1px solid %(line)s; padding: 7px 6px; }
QProgressBar { background: %(line)s; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }
QProgressBar::chunk { background: %(accent)s; border-radius: 3px; }
QScrollBar:vertical { background: transparent; width: 10px; } QScrollBar::handle:vertical { background: %(line)s; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; } QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; } QScrollBar::handle:horizontal { background: %(line)s; border-radius: 5px; }
QSlider::groove:horizontal { height: 4px; background: %(line)s; border-radius: 2px; }
QSlider::handle:horizontal { background: %(accent)s; width: 14px; margin: -5px 0; border-radius: 7px; }
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 2px; }
QCheckBox { background: transparent; spacing: 8px; }
QToolTip { background: %(panel)s; color: %(text)s; border: 1px solid %(line)s; }
""" % c
