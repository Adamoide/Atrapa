"""Animación breve al abrir Atrapa: el logo se monta pieza a pieza (aparece el fondo, la red se
dibuja, la flecha cae dentro y la red la recoge con un pequeño rebote). Sin texto.
Un clic o una tecla la saltan."""
from PySide6.QtCore import QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget
from . import style

SIZE = 320            # lado de la ventanita
LOGO = 150            # lado del logo dentro de ella
DURATION = 1800       # ms
# Colores del logo (los mismos que style.LOGO).
TILE, ARROW, NET = "#12352F", "#E9A23B", "#EEF2F0"


def _ease_out(t):
    return 1 - (1 - t) ** 3


def _back(t):
    """Llega un poco más allá y vuelve: da un rebote suave."""
    s = 1.7
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def _bounce(t):
    """Caída con un botecito al llegar."""
    if t < .7:
        return (t / .7) ** 2
    u = (t - .7) / .3
    return 1 - .12 * 4 * u * (1 - u)


def _span(t, a, b):
    """Progreso 0..1 de t dentro del tramo [a, b]."""
    return min(1.0, max(0.0, (t - a) / (b - a)))


def _net(sag):
    """La red del logo (en coordenadas 0..64); sag la hunde un poco al recoger la flecha."""
    path = QPainterPath(QPointF(11, 33))
    path.cubicTo(QPointF(13, 46 + sag), QPointF(21, 53 + sag), QPointF(32, 53 + sag))
    path.cubicTo(QPointF(43, 53 + sag), QPointF(51, 46 + sag), QPointF(53, 33))
    return path


def _part(path, a, b, n=48):
    """Trozo de un trazo entre los porcentajes a y b, para ir dibujándolo."""
    out = QPainterPath(path.pointAtPercent(a))
    for i in range(1, n + 1):
        out.lineTo(path.pointAtPercent(a + (b - a) * i / n))
    return out


class Intro(QWidget):
    done = Signal()

    def __init__(self, settings):
        super().__init__(None, Qt.FramelessWindowHint | Qt.SplashScreen | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFixedSize(SIZE, SIZE)
        self.c = style.colors(settings["tema"], settings["accent"])
        self.t, self.finished = 0.0, False
        self.anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=DURATION)
        self.anim.valueChanged.connect(self.step)
        self.anim.finished.connect(self.finish)
        screen = QGuiApplication.primaryScreen()
        if screen:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def start(self):
        self.anim.start()

    def step(self, v):
        self.t = v
        # Al final se desvanece toda la ventanita mientras aparece la de Atrapa.
        self.setWindowOpacity(1 - _span(v, .86, 1.0))
        self.update()

    def finish(self):
        if not self.finished:
            self.finished = True
            self.anim.stop()
            self.done.emit()
            self.close()

    def mousePressEvent(self, e):
        self.finish()

    def keyPressEvent(self, e):
        self.finish()

    def paintEvent(self, e):
        t, c = self.t, self.c
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        mid = SIZE / 2
        # Fondo: tarjeta redonda del color del tema (ya está mientras se prepara la ventana).
        p.setPen(QColor(c["line"]))
        p.setBrush(QColor(c["panel"]))
        p.drawRoundedRect(QRectF(1, 1, SIZE - 2, SIZE - 2), 28, 28)
        # Onda del color principal cuando la red recoge la flecha.
        ring = _span(t, .62, .88)
        if 0 < ring < 1:
            p.setOpacity(1 - ring)
            p.setPen(QPen(QColor(c["accent"]), 3))
            p.setBrush(Qt.NoBrush)
            rad = LOGO * .55 + 60 * _ease_out(ring)
            p.drawEllipse(QRectF(mid - rad, mid - rad, rad * 2, rad * 2))
        # A partir de aquí se dibuja en las coordenadas del logo (0..64).
        tile = _span(t, 0, .22)
        if tile <= 0:
            p.end()
            return
        scale = LOGO / 64 * (.6 + .4 * _back(tile))
        p.translate(mid, mid)
        p.scale(scale, scale)
        p.translate(-32, -32)
        p.setOpacity(min(1.0, tile * 2))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TILE))
        p.drawRoundedRect(QRectF(0, 0, 64, 64), 15, 15)
        card = QPainterPath()
        card.addRoundedRect(QRectF(0, 0, 64, 64), 15, 15)
        p.setClipPath(card)                         # la flecha entra desde arriba sin salirse de la tarjeta
        p.setOpacity(1.0)
        p.setBrush(Qt.NoBrush)
        # La red se dibuja desde el centro hacia los lados.
        draw = _ease_out(_span(t, .15, .42))
        catch = _span(t, .50, .68)
        sag = 3.5 * 4 * catch * (1 - catch)             # se hunde y vuelve
        if draw > 0:
            p.setPen(QPen(QColor(NET), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(_part(_net(sag), .5 - draw / 2, .5 + draw / 2))
        # La flecha cae dentro de la red.
        fall = _span(t, .30, .58)
        if fall > 0:
            dy = -48 * (1 - _bounce(fall)) + sag * .8
            arrow = QPainterPath(QPointF(32, 11 + dy))
            arrow.lineTo(32, 36 + dy)
            arrow.moveTo(21, 26 + dy)
            arrow.lineTo(32, 37 + dy)
            arrow.lineTo(43, 26 + dy)
            p.setPen(QPen(QColor(ARROW), 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(arrow)
        p.end()
