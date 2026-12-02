import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPoint, QRectF, QSettings, Qt, QTimer, QVariantAnimation
from PySide6.QtCore import QRect, QSize, QSocketNotifier, QUrl
from PySide6.QtGui import QActionGroup, QColor, QFont, QFontMetrics, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMenu, QToolButton,
                               QPushButton, QScrollArea, QSizePolicy, QSystemTrayIcon, QVBoxLayout, QWidget, QHeaderView,
                               QTableWidget, QTableWidgetItem)

from discosapp import iconos, nucleo
from discosapp.inicio import al_iniciar, cambiar_modo, poner_al_iniciar

ICONO = Path(__file__).with_name("icono.svg")
CACHE = Path.home() / ".cache" / "discos"
FONDO = "org.gnome.desktop.background"
CADA = 3000  # ms entre lecturas: así aparece un USB recién conectado

def gs(*args):
    try:
        return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def mezcla(a, b, t):
    """Color entre a y b (t = 0 → a, 1 → b)."""
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in ((a.red(), b.red()), (a.green(), b.green()),
                                                         (a.blue(), b.blue())))).name()


def tema(fondo, texto, ok, serie):
    """Arma un tema completo con 4 datos: el resto de tonos se mezcla del fondo, el texto y el acento."""
    claro = QColor(fondo).lightnessF() > 0.5
    return dict(fondo=fondo, texto=texto, ok=ok, serie=serie,
                tarjeta=mezcla(fondo, "#ffffff", .6) if claro else mezcla(fondo, texto, .07),
                tile=mezcla(fondo, "#ffffff", .85) if claro else mezcla(fondo, texto, .03),
                borde=mezcla(fondo, texto, .14), marco=mezcla(fondo, texto, .25),
                panel=mezcla(fondo, ok, .08), panel_borde=mezcla(fondo, ok, .35),
                suave=mezcla(texto, fondo, .4), pista=mezcla(fondo, texto, .12),
                aviso="#d97706" if claro else "#fbbf24", peligro="#dc2626" if claro else "#f87171")


# Las 10 paletas de Coolors (más Neón) que eligió el usuario. Orden de serie = orden del mapa:
# 0 EFI, 1 Reservada, 2 Windows, 3 Recuperación, 4 Sistema (2 y 4 son las grandes: deben contrastar)
TEMAS = {
    "Brisa": tema("#f8f3f4", "#2a2230", "#2b91b3", ["#63b4bf", "#eb9fc2", "#2b91b3", "#a3d9bf", "#b45167", "#e86da5"]),
    "Caramelo": tema("#f5f4fc", "#272543", "#6f68d6", ["#7cbeec", "#b0b0da", "#8b85df", "#86afe4", "#f4a3b4", "#fecbd5"]),
    "Jardín": tema("#fbf9ef", "#1f2a24", "#148b64", ["#f2d98a", "#fed0c5", "#64c07c", "#148b64", "#d58c97", "#fed0c5"]),
    "Glaciar": tema("#f4f0ec", "#14233a", "#0d458b", ["#cedecf", "#c3afb3", "#72a5b7", "#a08890", "#0d458b", "#cedecf"]),
    "Retro": tema("#26211f", "#f5f1ee", "#f9c065", ["#c0c0c0", "#898989", "#f9c065", "#87646d", "#ccf9f0", "#c0c0c0"]),
    "Pop": tema("#011527", "#eaf4fb", "#58c0ef", ["#9bc641", "#fee168", "#58c0ef", "#9bc641", "#fd6257", "#fee168"]),
    "Atardecer": tema("#1b1740", "#fdf3ec", "#f6b82f", ["#f6b82f", "#f8ac83", "#f15e22", "#ef8827", "#7779e9", "#f59765"]),
    "Hechizo": tema("#1f0320", "#f5ecff", "#a289e0", ["#bcd5ec", "#d0fdff", "#a289e0", "#bcd5ec", "#a6f0a6", "#cdffcd"]),
    "Vibrante": tema("#0e0b1a", "#f4f2ff", "#e5c23f", ["#e5c23f", "#671ded", "#ef7325", "#cf1c4c", "#278fe0", "#671ded"]),
    "Crepúsculo": tema("#1a1533", "#fbf3ff", "#f5c63c", ["#f5c63c", "#7a5197", "#f47f6b", "#5344a9", "#bb5098", "#f5c63c"]),
    # Neón: negro tinta con cian, magenta y lima eléctricos; bordes encendidos y barras que brillan
    "Neón": {**tema("#06050d", "#f0f6ff", "#00f0ff", ["#b6ff00", "#ffe600", "#00f0ff", "#8b5cff", "#ff2bd6", "#b6ff00"]),
             "panel_borde": "#ff2bd6", "marco": "#00b8c4", "neon": True},
}

ESTILO = """
QWidget {{ background: {fondo}; color: {texto}; font-size: 14px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ border: none; background: {fondo}; }}
QFrame#tarjeta {{ background: {panel}; border: 1px solid {panel_borde}; border-radius: 16px; }}
QFrame#tile {{ background: {tile}; border: 1px solid {marco}; border-radius: 14px; }}
QToolButton#unidad {{ background: {tarjeta}; border: 2px solid {marco}; border-radius: 14px; padding: 10px 14px;
                     color: {texto}; font-weight: 600; }}
QToolButton#unidad:hover {{ border-color: {suave}; }}
QToolButton#unidad:checked {{ border-color: {ok}; background: {tile}; color: {ok}; }}
QFrame#tile:hover {{ border-color: {ok}; }}
QFrame#tarjeta QLabel, QFrame#tile QLabel, QFrame#tile QWidget {{ background: transparent; border: none; }}
QLabel#titulo {{ font-size: 24px; font-weight: 700; }}
QLabel#disco {{ font-size: 16px; font-weight: 600; }}
QLabel#nombre {{ font-size: 16px; font-weight: 700; }}
QLabel#libre {{ font-size: 20px; font-weight: 700; color: {ok}; }}
QLabel#ayuda {{ color: {suave}; font-size: 13px; }}
QPushButton {{ background: {tarjeta}; color: {suave}; border: 1px solid {borde}; border-radius: 15px;
              padding: 6px 14px; font-weight: 600; }}
QPushButton:hover {{ color: {texto}; }}
QPushButton:checked {{ background: {ok}; color: {fondo}; border-color: {ok}; }}
QToolButton#menu {{ background: {tarjeta}; color: {suave}; border: 1px solid {borde}; border-radius: 15px;
                   padding: 6px 14px; font-weight: 600; }}
QToolButton#menu:hover {{ color: {texto}; }}
QToolButton#menu::menu-indicator {{ image: none; }}
QMenu {{ background: {tarjeta}; border: 1px solid {marco}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px 8px 10px; border-radius: 7px; }}
QMenu::item:selected {{ background: {tile}; color: {ok}; }}
QMenu::item:checked {{ color: {ok}; font-weight: 700; }}
QMenu::indicator {{ width: 0; }}
QTableWidget {{ background: {tarjeta}; alternate-background-color: {tile}; border: 1px solid {borde}; border-radius: 10px; gridline-color: {borde}; }}
QHeaderView::section {{ background: {panel}; color: {suave}; border: none; padding: 6px; font-weight: 600; }}
QScrollBar:vertical {{ width: 8px; background: transparent; }}
QScrollBar::handle:vertical {{ background: {borde}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""


def color_uso(frac, t):
    return t["ok"] if frac < 0.75 else t["aviso"] if frac < 0.9 else t["peligro"]


def etiqueta(texto="", nombre=None):
    e = QLabel(texto, wordWrap=True)
    if nombre:
        e.setObjectName(nombre)
    return e


class Barra(QWidget):
    """Barra horizontal que se llena con animación hasta el porcentaje usado."""

    def __init__(self, tema, color=None):
        super().__init__()
        self.tema, self.valor, self.color = tema, 0.0, color
        self.halo = 6 if tema.get("neon") else 0  # margen donde se pinta el brillo de neón
        self.setFixedHeight(24 + 2 * self.halo)
        self.anim = QVariantAnimation(self, duration=1100, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self.poner)

    def ir_a(self, frac):
        self.anim.stop()
        self.anim.setStartValue(self.valor)
        self.anim.setEndValue(float(frac))
        self.anim.start()

    def poner(self, v):
        self.valor = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        h = self.halo
        pista = QRectF(self.rect()).adjusted(h, h, -h, -h)
        radio = pista.height() / 2
        p.setBrush(QColor(self.tema["pista"]))
        p.drawRoundedRect(pista, radio, radio)
        ancho = h + max(pista.width() * self.valor, pista.height())
        relleno = QColor(self.color or color_uso(self.valor, self.tema))
        if self.valor > 0:
            lleno = QRectF(h, h, ancho - h, pista.height())
            for k in range(h, 0, -1):  # capas cada vez más anchas y transparentes = halo de neón
                halo = QColor(relleno)
                halo.setAlpha(90 // k)
                p.setBrush(halo)
                p.drawRoundedRect(lleno.adjusted(-k, -k, k, k), radio + k, radio + k)
            p.setBrush(relleno)
            p.drawRoundedRect(lleno, radio, radio)
        p.setFont(QFont(self.font().family(), 10, QFont.Bold))
        texto = f"{self.valor * 100:.0f}% ocupado"
        caja = self.rect().adjusted(0, 0, -14 - h, 0)
        # la parte del texto que cae sobre el relleno va en negro o blanco según lo claro del relleno
        for clip, color in ((QRectF(ancho, 0, self.width(), self.height()), self.tema["texto"]),
                            (QRectF(0, 0, ancho if self.valor > 0 else 0, self.height()),
                             "#111111" if relleno.lightnessF() > 0.6 else "#ffffff")):
            p.setClipRect(clip)
            p.setPen(QColor(color))
            p.drawText(caja, Qt.AlignVCenter | Qt.AlignRight, texto)


class Interruptor(QCheckBox):
    """Casilla con forma de interruptor: píldora con un círculo que se desliza (como en Buscador Ágil)."""

    def __init__(self, texto, tema, activo):
        super().__init__(texto, checked=activo, cursor=Qt.PointingHandCursor)
        self.tema, self.pos_ = tema, float(activo)
        self.anim = QVariantAnimation(self, duration=140, valueChanged=self.mover)
        self.toggled.connect(lambda si: (self.anim.stop(), self.anim.setStartValue(self.pos_),
                                         self.anim.setEndValue(float(si)), self.anim.start()))

    def mover(self, v):
        self.pos_ = v
        self.update()

    def sizeHint(self):
        return QSize(50 + self.fontMetrics().horizontalAdvance(self.text()), 26)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = (self.height() - 20) / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(mezcla(self.tema["marco"], self.tema["ok"], self.pos_)))
        p.drawRoundedRect(QRectF(0, y, 38, 20), 10, 10)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(2 + 18 * self.pos_, y + 2, 16, 16))
        p.setPen(QColor(self.tema["texto"]))
        p.drawText(self.rect().adjusted(46, 0, 0, 0), Qt.AlignVCenter, self.text())


class Mapa(QWidget):
    """Barra partida en trozos proporcionales al tamaño de cada partición (como un mapa del disco)."""

    def __init__(self, partes, tema):
        super().__init__()
        self.partes, self.tema = partes, tema
        self.setFixedHeight(44)
        self.setMouseTracking(True)

    def trozos(self):
        """(x, ancho, parte). Cada trozo mide al menos 8 px para que las particiones chicas se vean."""
        total, minimo, hueco = sum(p["tamano"] for p in self.partes) or 1, 8, 3
        util = self.width() - hueco * (len(self.partes) - 1) - minimo * len(self.partes)
        x, salida = 0.0, []
        for p in self.partes:
            ancho = minimo + max(0, util) * p["tamano"] / total
            salida.append((x, ancho, p))
            x += ancho + hueco
        return salida

    def color(self, i, p):
        return self.tema["pista"] if p["nombre"] == "Sin asignar" else self.tema["serie"][i % len(self.tema["serie"])]

    def paintEvent(self, _):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(Qt.NoPen)
        for i, (x, ancho, p) in enumerate(self.trozos()):
            pintor.setBrush(QColor(self.color(i, p)))
            pintor.drawRoundedRect(QRectF(x, 0, ancho, self.height()), 8, 8)

    def mouseMoveEvent(self, e):
        for x, ancho, p in self.trozos():
            if x <= e.position().x() <= x + ancho:
                self.setToolTip(f"{p['nombre']}  ·  {nucleo.legible(p['tamano'])}  {p['fs']}  {p['dev']}".strip())

    def leyenda(self):
        """Lista con un cuadradito del color de cada trozo, una partición por línea."""
        return "<br>".join(
            f'<span style="color:{self.color(i, p)}">■</span>&nbsp;{p["nombre"].replace(" ", "&nbsp;")}&nbsp;'
            f'<span style="color:{self.tema["suave"]}">{nucleo.legible(p["tamano"]).replace(" ", "&nbsp;")}'
            f'{" · " + p["fs"] if p["fs"] else ""}'
            f'{"" if p["punto"] or p["nombre"] == "Sin asignar" else " · sin&nbsp;montar"}</span>'
            for i, p in enumerate(self.partes))


class Tile(QFrame):
    def __init__(self, parte, tema, color=None):
        super().__init__(objectName="tile")
        self.setAttribute(Qt.WA_Hover)
        self.setCursor(Qt.PointingHandCursor)
        self.punto = parte["punto"]
        self.setToolTip(f"Abrir {self.punto}")
        caja = QVBoxLayout(self)
        caja.setContentsMargins(16, 12, 16, 12)
        caja.setSpacing(6)
        fila = QHBoxLayout()
        self.nombre = etiqueta("", "nombre")
        self.libre = etiqueta("", "libre")
        self.libre.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        fila.addWidget(self.nombre, 1)
        fila.addWidget(self.libre)
        caja.addLayout(fila)
        self.barra = Barra(tema, color)
        caja.addWidget(self.barra)
        self.detalle = etiqueta("", "ayuda")
        caja.addWidget(self.detalle)
        self.frac = None
        self.actualizar(parte)

    def actualizar(self, parte):
        self.nombre.setText(parte["nombre"])
        self.libre.setText(f"{nucleo.legible(parte['libre'])} libres")
        self.detalle.setText(f"{nucleo.legible(parte['usado'])} usados de {nucleo.legible(parte['total'])}  ·  {parte['fs']}  ·  {parte['punto']}")
        frac = parte["usado"] / parte["total"]
        if frac != self.frac:  # solo se anima si cambió el espacio
            self.frac = frac
            self.barra.ir_a(frac)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            subprocess.Popen(["xdg-open", self.punto], start_new_session=True)


class Flotante(QWidget):
    """Ventanita sin fondo, siempre encima de todo: cada unidad con sus particiones y una barra fina de uso.
    Se arrastra con el ratón; doble clic abre la ventana principal."""
    ANCHO, PAD = 270, 10

    def __init__(self, principal):
        super().__init__(None)
        self.poner_capa(principal.ajustes.value("flotante_fondo", True, type=bool))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")  # la hoja global pintaría el fondo del tema
        self.setWindowTitle("Discos flotante")
        self.setToolTip("Arrastra para mover · doble clic abre Discos · clic derecho: más opciones")
        self.principal, self.discos, self.agarre = principal, [], None
        self.acoplada = principal.ajustes.value("flotante_acoplada", False, type=bool)
        self.ultimo, self.vuelta = None, 0

    def actualizar(self, discos, tema):
        self.discos, self.tema = discos, tema
        filas = sum(1 + len(d["particiones"]) for d in discos)
        self.setFixedSize(self.ANCHO, max(40, self.PAD * 2 + filas * 34))
        self.update()
        if self.acoplada:
            self.pintar_fondo()

    def acoplar(self, si):
        self.acoplada = si
        self.principal.ajustes.setValue("flotante_acoplada", si)
        self.principal.accion_acoplar.setChecked(si)
        self.principal.boton_flotante.setChecked(True)
        self.principal.poner_flotante(True)

    def pintar_fondo(self):
        """Acoplada: se dibuja dentro del fondo de pantalla. Así queda inmóvil y detrás de los iconos;
        una ventana no puede, porque los iconos (DING) se vuelven a poner debajo de todo."""
        claro = gs("get", FONDO, "picture-uri")
        if not claro:
            return  # sin gsettings (no es GNOME)
        if str(CACHE) not in claro:  # fondo del usuario (o lo cambió mientras estaba acoplada): ese es el original
            self.principal.ajustes.setValue("fondo_original", [claro, gs("get", FONDO, "picture-uri-dark")])
            self.ultimo = None
        # Solo se compara la flotante (pequeña): el fondo de pantalla entero se arma solo si cambió, y no se guarda en RAM
        dibujo = QImage(self.size(), QImage.Format_ARGB32_Premultiplied)
        dibujo.fill(Qt.transparent)
        self.render(dibujo, QPoint(), renderFlags=QWidget.DrawChildren)
        clave = (dibujo, self.pos())
        if clave == self.ultimo:
            return  # nada cambió: no se reescribe el fondo cada 3 s
        self.ultimo = clave
        original = self.principal.ajustes.value("fondo_original")
        # shortcut: solo pantalla principal y ajuste «zoom» (el de este equipo); si hay 2 monitores, usar su geometría
        pantalla = QApplication.primaryScreen().geometry()
        img = QImage(QUrl(original[0].strip("'")).toLocalFile())
        if img.isNull():
            img = QImage(pantalla.size(), QImage.Format_RGB32)
            img.fill(Qt.black)
        img = img.scaled(pantalla.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        img = img.copy(QRect(QPoint((img.width() - pantalla.width()) // 2,
                                    (img.height() - pantalla.height()) // 2), pantalla.size()))
        p = QPainter(img)
        p.drawImage(self.pos() - pantalla.topLeft(), dibujo)
        p.end()
        self.vuelta += 1
        CACHE.mkdir(parents=True, exist_ok=True)
        ruta = CACHE / f"fondo-{self.vuelta % 2}.png"  # nombre alterno: con el mismo GNOME no recarga la imagen
        img.save(str(ruta))
        uri = QUrl.fromLocalFile(str(ruta)).toString()
        gs("set", FONDO, "picture-uri", uri)
        gs("set", FONDO, "picture-uri-dark", uri)

    def quitar_fondo(self):
        """Devuelve el fondo original, si el puesto ahora es el nuestro."""
        original = self.principal.ajustes.value("fondo_original")
        if original and str(CACHE) in gs("get", FONDO, "picture-uri"):
            gs("set", FONDO, "picture-uri", original[0])
            gs("set", FONDO, "picture-uri-dark", original[1])
        self.ultimo = None

    def texto(self, p, x, y, txt, tam, negrita=False, color="#ffffff", derecha=False):
        """Texto blanco con contorno oscuro: se lee sobre cualquier fondo de escritorio."""
        fuente = QFont(self.font().family(), tam, QFont.Bold if negrita else QFont.DemiBold)
        if derecha:
            x -= QFontMetrics(fuente).horizontalAdvance(txt)
        camino = QPainterPath()
        camino.addText(x, y, fuente, txt)
        p.strokePath(camino, QPen(QColor(0, 0, 0, 170), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.fillPath(camino, QColor(color))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x, y, ancho = self.PAD, self.PAD, self.ANCHO - 2 * self.PAD
        for d in self.discos:
            colores = {m["dev"]: self.tema["serie"][i % len(self.tema["serie"])] for i, m in enumerate(d["mapa"])}
            y += 20
            titulo = QFontMetrics(QFont(self.font().family(), 10, QFont.Bold)).elidedText(
                f"{d['tipo']}  ·  {d['modelo']}", Qt.ElideRight, ancho)
            self.texto(p, x, y, titulo, 10, True, self.tema["ok"])
            y += 6
            for parte in d["particiones"]:
                y += 16
                self.texto(p, x + 4, y, parte["nombre"][:18], 9)
                self.texto(p, x + ancho, y, f"{nucleo.legible(parte['libre'])} libres", 9, derecha=True)
                y += 6
                frac = parte["usado"] / parte["total"]
                barra = QRectF(x + 4, y, ancho - 4, 6)
                p.setPen(QPen(QColor(0, 0, 0, 150), 1))
                p.setBrush(QColor(255, 255, 255, 70))
                p.drawRoundedRect(barra, 3, 3)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(colores.get(parte["dev"]) or color_uso(frac, self.tema)))
                p.drawRoundedRect(QRectF(barra.x(), y, max(barra.width() * frac, 6), 6), 3, 3)
                y += 6
        if not self.discos:
            self.texto(p, x, y + 18, "Sin unidades montadas", 10)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.agarre = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.agarre is not None:
            self.move(e.globalPosition().toPoint() - self.agarre)

    def mouseReleaseEvent(self, _):
        if self.agarre is not None:
            self.agarre = None
            self.principal.ajustes.setValue("flotante_pos", self.pos())

    def cambiar_capa(self, fondo):
        self.principal.ajustes.setValue("flotante_fondo", fondo)
        self.poner_capa(fondo)

    def mouseDoubleClickEvent(self, _):
        self.principal.mostrar_ventana()

    def poner_capa(self, fondo):
        """fondo=True: pegada al escritorio, debajo de las apps; False: encima de todo."""
        self.fondo = fondo
        capa = Qt.WindowStaysOnBottomHint if fondo else Qt.WindowStaysOnTopHint
        visible = self.isVisible()
        self.hide()
        self.destroy()  # X11 solo lee la capa al crear la ventana: se rehace de cero
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | capa)
        if visible:
            self.show()

    def showEvent(self, e):
        super().showEvent(e)
        # Super+D esconde todo salvo escritorio y docks; Qt 6 no deja elegir «dock», así que se marca con xprop.
        # Con BELOW el dock queda al fondo; sin BELOW, encima de todo.
        try:
            subprocess.run(["xprop", "-id", str(int(self.winId())), "-f", "_NET_WM_WINDOW_TYPE", "32a",
                            "-set", "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_DOCK"], timeout=3)
        except (OSError, subprocess.SubprocessError):
            pass  # sin xprop (o en Wayland) solo pasa que Super+D la esconde

    def contextMenuEvent(self, e):
        menu = QMenu()  # sin padre: si fuera hijo heredaría el fondo transparente
        menu.addAction("⟳  Actualizar", self.principal.recargar)
        menu.addSeparator()
        grupo = QActionGroup(menu)
        for texto, fondo in (("En el escritorio", True), ("Encima de todo", False)):
            accion = menu.addAction(texto)
            accion.setCheckable(True)
            accion.setChecked(self.fondo == fondo)
            accion.triggered.connect(lambda _=False, f=fondo: self.cambiar_capa(f))
            grupo.addAction(accion)
        menu.addSeparator()
        menu.addAction("Acoplar al escritorio (inmóvil, detrás de los iconos)", lambda: self.acoplar(True))
        menu.addSeparator()
        menu.addMenu(self.principal.menu_temas)
        menu.addMenu(self.principal.menu_iconos)
        menu.addSeparator()
        menu.addAction("Salir de Discos", QApplication.instance().quit)
        menu.exec(e.globalPos())


class Ventana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Discos")
        self.setWindowIcon(QIcon(str(ICONO)))
        self.resize(1000, 720)
        self.ajustes = QSettings("discos", "discos")
        nombre = self.ajustes.value("tema", "Pop")
        nombre = nombre if nombre in TEMAS else "Pop"  # p. ej. "Noche", de antes de las paletas Coolors
        self.tema = TEMAS[nombre]
        self.firma, self.tiles, self.tarjetas, self.elegido, self.discos = None, {}, {}, None, []

        central = QWidget()
        caja = QVBoxLayout(central)
        caja.setContentsMargins(24, 20, 24, 20)
        caja.setSpacing(16)
        self.setCentralWidget(central)

        cabecera = QHBoxLayout()
        cabecera.setSpacing(10)  # igual entre Modo básico, Flotante, Actualizar, Iconos y Tema
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(etiqueta("Discos", "titulo"))
        self.resumen = etiqueta("", "ayuda")
        textos.addWidget(self.resumen)
        cabecera.addLayout(textos, 1)
        cabecera.addWidget(self.crear_menu_temas(nombre))
        actualizar = QPushButton("⟳  Actualizar", cursor=Qt.PointingHandCursor)
        actualizar.setToolTip("Vuelve a leer las unidades y su salud")
        actualizar.clicked.connect(self.recargar)
        self.flotante = Flotante(self)
        self.boton_flotante = QPushButton("⧉  Flotante", checkable=True, cursor=Qt.PointingHandCursor)
        self.boton_flotante.setToolTip("Muestra las unidades en una ventanita sin fondo, siempre encima de todo")
        self.boton_flotante.toggled.connect(self.poner_flotante)
        cabecera.insertWidget(1, self.boton_flotante)
        cabecera.insertWidget(2, actualizar)
        cabecera.insertWidget(3, self.crear_menu_iconos())
        basico = QPushButton("▭  Modo básico", cursor=Qt.PointingHandCursor)
        basico.setToolTip("Versión sencilla que gasta unas 3 veces menos memoria")
        basico.clicked.connect(self.modo_basico)
        cabecera.insertWidget(1, basico)
        caja.addLayout(cabecera)

        self.scroll = QScrollArea(widgetResizable=True)
        caja.addWidget(self.scroll, 1)
        pie = QHBoxLayout()
        pie.addWidget(etiqueta("Haz clic en una unidad para abrirla. Se actualiza solo al conectar o quitar un USB.",
                               "ayuda"), 1)
        self.inicio = Interruptor("Abrir al iniciar Zorin", self.tema, al_iniciar())
        self.inicio.toggled.connect(poner_al_iniciar)
        pie.addWidget(self.inicio)
        caja.addLayout(pie)

        QApplication.instance().setStyleSheet(ESTILO.format(**self.tema))
        self.reloj = QTimer(self, interval=CADA, timeout=self.refrescar)
        self.reloj.start()
        self.refrescar()
        self.boton_flotante.setChecked(self.ajustes.value("flotante", False, type=bool))
        self.crear_bandeja()

    def crear_bandeja(self):
        """Icono junto a Remmina/Surfshark: al cerrar con la X, Discos sigue vivo ahí (y la flotante también)."""
        self.bandeja = QSystemTrayIcon(QIcon(str(ICONO)), self, toolTip="Discos")
        menu = QMenu()
        menu.addAction("Abrir Discos", self.mostrar_ventana)
        self.accion_flotante = menu.addAction("Flotante")
        self.accion_flotante.setCheckable(True)
        self.accion_flotante.setChecked(self.boton_flotante.isChecked())
        self.accion_flotante.toggled.connect(self.boton_flotante.setChecked)
        self.boton_flotante.toggled.connect(self.accion_flotante.setChecked)
        self.accion_acoplar = menu.addAction("Acoplada al escritorio")
        self.accion_acoplar.setCheckable(True)
        self.accion_acoplar.setChecked(self.flotante.acoplada)
        self.accion_acoplar.triggered.connect(self.flotante.acoplar)
        menu.addSeparator()
        menu.addAction("Salir", QApplication.instance().quit)
        self.bandeja.setContextMenu(menu)
        self.bandeja.activated.connect(lambda motivo: motivo == QSystemTrayIcon.Trigger and self.mostrar_ventana())
        self.bandeja.show()

    def modo_basico(self):
        self.flotante.quitar_fondo()  # el reinicio no pasa por aboutToQuit
        cambiar_modo("basico")

    def mostrar_ventana(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def poner_flotante(self, activo):
        self.ajustes.setValue("flotante", activo)
        if not (activo and self.flotante.acoplada):
            self.flotante.quitar_fondo()
        if not activo:
            self.flotante.hide()
            return
        pantalla = QApplication.primaryScreen().availableGeometry()
        self.flotante.move(self.ajustes.value("flotante_pos", pantalla.topRight() - QPoint(Flotante.ANCHO + 20, -20)))
        self.flotante.actualizar(self.discos, self.tema)
        self.flotante.setVisible(not self.flotante.acoplada)

    def closeEvent(self, e):
        if self.boton_flotante.isChecked() and QSystemTrayIcon.isSystemTrayAvailable():
            e.ignore()  # con flotante, la X la manda a la bandeja; sin flotante, sale
            self.hide()
            return
        QApplication.instance().quit()  # sin flotante (o sin bandeja): cerrar es salir

    def crear_menu_temas(self, nombre):
        """Botón «Tema» con lista desplegable; cada opción muestra una muestra de sus colores."""
        boton = QToolButton(objectName="menu", text="Tema  ▾", cursor=Qt.PointingHandCursor,
                            popupMode=QToolButton.InstantPopup)
        boton.setToolTip("Elegir los colores de la ventana")
        menu = self.menu_temas = QMenu("Tema", boton)  # el clic derecho de la flotante usa este mismo menú
        menu.setStyleSheet("QMenu { icon-size: 32px; }")
        grupo = QActionGroup(menu)
        for n, t in TEMAS.items():
            muestra = QPixmap(64, 64)
            muestra.fill(Qt.transparent)
            p = QPainter(muestra)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(t["marco"]), 2))
            p.setBrush(QColor(t["fondo"]))
            p.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
            p.setPen(Qt.NoPen)
            for i, c in enumerate((t["ok"], t["serie"][1], t["serie"][2])):
                p.setBrush(QColor(c))
                p.drawEllipse(QRectF(10 + i * 16, 24, 14, 14))
            p.end()
            accion = menu.addAction(QIcon(muestra), n)
            accion.setCheckable(True)
            accion.setChecked(n == nombre)
            accion.triggered.connect(lambda _=False, n=n: self.cambiar_tema(n))
            grupo.addAction(accion)
        boton.setMenu(menu)
        return boton

    def crear_menu_iconos(self):
        """Botón con lista desplegable de los paquetes de iconos; cada opción muestra su USB de muestra."""
        estilo = self.ajustes.value("iconos", "Realista")
        self.estilo = estilo if estilo in iconos.ESTILOS else "Realista"  # p. ej. "Insignia", que ya no existe
        self.boton_iconos = QToolButton(objectName="menu", text="Iconos  ▾", cursor=Qt.PointingHandCursor,
                                        popupMode=QToolButton.InstantPopup)
        self.boton_iconos.setToolTip("Elegir el estilo de los dibujos de las unidades")
        self.menu_iconos = QMenu("Iconos", self.boton_iconos)
        self.menu_iconos.setStyleSheet("QMenu { icon-size: 32px; }")
        grupo = QActionGroup(self.menu_iconos)
        for e in iconos.ESTILOS:
            accion = self.menu_iconos.addAction(e)
            accion.setCheckable(True)
            accion.setChecked(e == self.estilo)
            accion.triggered.connect(lambda _=False, e=e: self.cambiar_iconos(e))
            grupo.addAction(accion)
        self.boton_iconos.setMenu(self.menu_iconos)
        self.pintar_menu_iconos()
        return self.boton_iconos

    def pintar_menu_iconos(self):
        for accion in self.menu_iconos.actions():
            accion.setIcon(iconos.icono("USB", accion.text(), self.tema["ok"]))

    def cambiar_iconos(self, estilo):
        self.estilo = estilo
        self.ajustes.setValue("iconos", estilo)
        self.recargar()

    def recargar(self):
        self.firma = None  # fuerza reconstruir: también relee la salud
        self.refrescar()

    def cambiar_tema(self, nombre):
        self.ajustes.setValue("tema", nombre)
        self.tema = TEMAS[nombre]
        QApplication.instance().setStyleSheet(ESTILO.format(**self.tema))
        self.pintar_menu_iconos()
        self.inicio.tema = self.tema
        self.firma = None  # reconstruye: las barras vuelven a llenarse con los colores nuevos
        self.refrescar()

    def refrescar(self):
        try:
            discos = nucleo.unidades()
        except (OSError, ValueError, subprocess.SubprocessError):
            return  # lsblk falló esta vez: se queda lo último mostrado
        self.discos = discos
        if self.boton_flotante.isChecked():
            self.flotante.actualizar(discos, self.tema)
        libre = sum(p["libre"] for d in discos for p in d["particiones"])
        total = sum(p["total"] for d in discos for p in d["particiones"])
        self.resumen.setText(f"{nucleo.legible(libre)} libres de {nucleo.legible(total)} en "
                             f"{len(discos)} {'unidad' if len(discos) == 1 else 'unidades'}")
        firma = [(d["dev"], [p["punto"] for p in d["particiones"]], [(m["dev"], m["tamano"]) for m in d["mapa"]]) for d in discos]
        if firma != self.firma:
            self.firma = firma
            self.construir(discos)
        else:
            for d in discos:
                for p in d["particiones"]:
                    self.tiles[p["punto"]].actualizar(p)

    def chip_salud(self, dev):
        pct, estado, horas = nucleo.salud(dev)
        t = self.tema
        if estado is None:
            texto, color = "Salud: sin datos (este tipo de unidad no la informa)", t["suave"]
        else:
            color = {"Buena": t["ok"], "Desgastado": t["aviso"]}.get(estado, t["peligro"])
            texto = "  ·  ".join(x for x in (
                f"Salud {pct}%" if pct is not None else "Salud", estado,
                f"{horas:,} h de uso".replace(",", " ") if horas else "") if x)
        chip = QPushButton(texto + "  ›", cursor=Qt.PointingHandCursor)
        chip.setToolTip("Clic para ver todo lo que informa el disco (SMART). 100% = nuevo; "
                        "«Revisar» significa errores o aviso del disco: haz copia de seguridad.")
        chip.setStyleSheet(f"QPushButton {{ color: {color}; background: transparent; border: 1px solid {color}; "
                           f"border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 13px; }}"
                           f"QPushButton:hover {{ background: {t['tile']}; }}")
        chip.clicked.connect(lambda: self.ver_detalle(dev, texto, color))
        return chip

    def ver_detalle(self, dev, salud, color):
        """Ventana al estilo CrystalDiskInfo: salud grande, datos del disco y tabla SMART."""
        datos, cabecera, filas = nucleo.detalle(dev)
        dialogo = QDialog(self, windowTitle=f"Detalle de {dev}")
        dialogo.resize(720, 700)
        caja = QVBoxLayout(dialogo)
        caja.setContentsMargins(22, 20, 22, 20)
        caja.setSpacing(14)
        estado = etiqueta(salud, "titulo")
        estado.setStyleSheet(f"color: {color};")
        caja.addWidget(estado)
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(18)
        rejilla.setVerticalSpacing(6)
        for i, (nombre, valor) in enumerate(datos):
            fila, col = i // 2, (i % 2) * 2
            rejilla.addWidget(etiqueta(nombre, "ayuda"), fila, col)
            valor = etiqueta(str(valor))
            valor.setTextInteractionFlags(Qt.TextSelectableByMouse)
            rejilla.addWidget(valor, fila, col + 1)
        rejilla.setColumnStretch(1, 1)
        rejilla.setColumnStretch(3, 1)
        caja.addLayout(rejilla)
        if filas:
            tabla = QTableWidget(len(filas), len(cabecera), editTriggers=QTableWidget.NoEditTriggers,
                                 alternatingRowColors=True)
            tabla.setHorizontalHeaderLabels(cabecera)
            tabla.verticalHeader().hide()
            tabla.verticalHeader().setDefaultSectionSize(26)
            for r, fila in enumerate(filas):
                for c, valor in enumerate(fila):
                    tabla.setItem(r, c, QTableWidgetItem(valor))
            tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            tabla.horizontalHeader().setStretchLastSection(True)
            caja.addWidget(tabla, 1)
        else:
            caja.addWidget(etiqueta("Esta unidad no informa datos SMART (es normal en memorias USB y lectores de tarjetas).",
                                    "ayuda"))
            caja.addStretch()
        cerrar = QPushButton("Cerrar", cursor=Qt.PointingHandCursor)
        cerrar.clicked.connect(dialogo.accept)
        caja.addWidget(cerrar, 0, Qt.AlignRight)
        dialogo.exec()

    def construir(self, discos):
        cont = QWidget()
        caja = QVBoxLayout(cont)
        caja.setContentsMargins(0, 0, 6, 0)
        caja.setSpacing(16)
        self.tiles, self.tarjetas = {}, {}
        selector = QHBoxLayout()
        selector.setSpacing(12)
        grupo = QButtonGroup(cont)
        for d in discos:
            b = QToolButton(objectName="unidad", checkable=True, cursor=Qt.PointingHandCursor,
                            toolButtonStyle=Qt.ToolButtonTextUnderIcon)
            b.setIcon(iconos.icono(d["tipo"], self.estilo, self.tema["ok"]))
            b.setIconSize(QSize(48, 48))
            b.setText(f"{d['modelo']}\n{d['tipo']} · {nucleo.legible(d['tamano'])}")
            b.setMinimumWidth(150)
            b.clicked.connect(lambda _=False, dev=d["dev"]: self.mostrar(dev))
            grupo.addButton(b)
            selector.addWidget(b)
            self.tarjetas[d["dev"]] = b
        selector.addStretch()
        caja.addLayout(selector)
        for d in discos:
            tarjeta = QFrame(objectName="tarjeta")
            c = QVBoxLayout(tarjeta)
            c.setContentsMargins(20, 16, 20, 18)
            c.setSpacing(12)
            fila = QHBoxLayout()
            fila.addWidget(etiqueta(d["modelo"], "disco"), 1)
            fila.addWidget(etiqueta(f"{d['tipo']}  ·  {nucleo.legible(d['tamano'])}", "ayuda"))
            c.addLayout(fila)
            fila_info = QHBoxLayout()
            fila_info.setSpacing(18)
            fila_info.addWidget(self.chip_salud(d["dev"]))
            fila_info.addWidget(etiqueta(f"Modelo: {d['modelo']}  ·  Serie: {d['serie'] or 'no informa'}  ·  "
                                         f"{'🔒 Cifrado' if d['cifrado'] else 'Sin cifrar'}", "ayuda"), 1)
            c.addLayout(fila_info)
            mapa = Mapa(d["mapa"], self.tema)
            c.addWidget(etiqueta(f"Particiones ({len(d['mapa'])})", "ayuda"))
            fila_mapa = QHBoxLayout()
            fila_mapa.setSpacing(24)
            mapa.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            fila_mapa.addWidget(mapa, 55, Qt.AlignVCenter)
            leyenda = etiqueta(f'<div style="line-height:150%">{mapa.leyenda()}</div>')
            leyenda.setTextFormat(Qt.RichText)
            leyenda.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # respeta el 45 % aunque haya que partir líneas
            fila_mapa.addWidget(leyenda, 45)
            c.addLayout(fila_mapa)
            rejilla = QGridLayout()  # particiones lado a lado: todo cabe sin desplazarse
            rejilla.setSpacing(12)
            columnas = 3 if len(d["particiones"]) > 4 else 2
            # mismo color que su trozo en el mapa; LVM/cifradas no están en el mapa y usan el color por uso
            colores = {m["dev"]: mapa.color(i, m) for i, m in enumerate(d["mapa"])}
            for i, p in enumerate(d["particiones"]):
                t = self.tiles[p["punto"]] = Tile(p, self.tema, colores.get(p["dev"]))
                rejilla.addWidget(t, i // columnas, i % columnas)
            for col in range(columnas):
                rejilla.setColumnStretch(col, 1)
            c.addLayout(rejilla)
            caja.addWidget(tarjeta)
            self.tarjetas[d["dev"]] = (self.tarjetas[d["dev"]], tarjeta)
        if not discos:
            caja.addWidget(etiqueta("No hay unidades montadas.", "ayuda"))
        caja.addStretch()
        cont.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.scroll.setWidget(cont)
        if discos:
            self.mostrar(self.elegido if self.elegido in self.tarjetas else discos[0]["dev"])

    def mostrar(self, dev):
        """Solo se ve la tarjeta de la unidad elegida arriba."""
        self.elegido = dev
        for clave, (boton, tarjeta) in self.tarjetas.items():
            boton.setChecked(clave == dev)
            tarjeta.setVisible(clave == dev)


def main(yo):
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Discos")
    app.setDesktopFileName("discos")
    app.setQuitOnLastWindowClosed(False)  # la ventana se esconde en la bandeja; se sale desde su menú
    v = Ventana()
    aviso = QSocketNotifier(yo.fileno(), QSocketNotifier.Read)  # otra copia pidió abrirse: se muestra esta
    aviso.activated.connect(lambda: (yo.accept()[0].close(), v.mostrar_ventana()))
    app.aboutToQuit.connect(v.flotante.quitar_fondo)  # al salir vuelve el fondo de pantalla del usuario
    v.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    from discosapp.inicio import main as inicio
    inicio()
