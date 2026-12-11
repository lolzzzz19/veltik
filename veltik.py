import os, subprocess, sys, time

# --- Vigilante (solo Mac, app instalada): lanza la app real y, si se cierra sola, muestra por qué ---
if getattr(sys, "frozen", False) and sys.platform == "darwin" and not os.environ.get("VELTIK_HIJO"):
    _carpeta = os.path.expanduser("~/Library/Application Support/VeltikDatos")
    os.makedirs(_carpeta, exist_ok=True)
    _ruta = os.path.join(_carpeta, "arranque.log")
    _t0 = time.time()
    with open(_ruta, "w") as _f:
        _p = subprocess.run([sys.executable] + sys.argv[1:], stdout=_f, stderr=subprocess.STDOUT,
                            env=dict(os.environ, VELTIK_HIJO="1"))
    if _p.returncode != 0 or time.time() - _t0 < 8:
        try:
            _txt = open(_ruta, errors="replace").read()[-900:]
        except OSError:
            _txt = ""
        _txt = _txt.replace("\\", "/").replace('"', "'")
        subprocess.run(["osascript", "-e",
            'display dialog "Veltik se cerro (codigo %s, %.1f s).\n\n%s" buttons {"OK"} with icon stop'
            % (_p.returncode, time.time() - _t0, _txt)])
    sys.exit(_p.returncode)

import json, math, os, re, shutil, subprocess, sys, uuid
from urllib.parse import quote_plus

MAC = sys.platform == "darwin"
WIN = sys.platform == "win32"
if WIN:
    import ctypes

def _fatal(txt):
    """Si Veltik no puede arrancar: guarda el error y lo muestra en un cartel."""
    try:
        base = os.path.expanduser("~/Library/Application Support") if MAC else os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        d = os.path.join(base, "VeltikDatos")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "error.log"), "a", encoding="utf-8") as f:
            f.write(txt + "\n")
    except OSError:
        pass
    if MAC:
        msg = txt[-700:].replace("\\", "/").replace('"', "'")
        subprocess.run(["osascript", "-e",
            'display dialog "Veltik no pudo iniciar:\n\n' + msg + '" buttons {"OK"} with icon stop'])

# Qt6 (PySide6) en Macs modernas; Qt5 (PySide2) en Macs viejas (macOS 10.13 a 10.15, Core 2 Duo)
try:
    from PySide6.QtCore import QUrl, Qt, QVariantAnimation, QEasingCurve, QTimer, QRectF, QPointF, QStringListModel
    from PySide6.QtGui import QKeySequence, QShortcut, QIcon, QPainter, QPainterPath, QPen, QColor, QFont
    from PySide6.QtWidgets import (QApplication, QMainWindow, QTabBar, QStackedWidget, QWidget,
        QHBoxLayout, QVBoxLayout, QAbstractButton, QLineEdit, QFileDialog, QCompleter,
        QMenu, QMessageBox, QToolBar, QToolButton, QInputDialog)
    from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
    from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage, QWebEngineSettings, QWebEngineUrlRequestInterceptor
    from PySide6.QtWebEngineWidgets import QWebEngineView
    QT6 = True
except ImportError:
    try:
        from PySide2.QtCore import QUrl, Qt, QVariantAnimation, QEasingCurve, QTimer, QRectF, QPointF, QStringListModel
        from PySide2.QtGui import QKeySequence, QIcon, QPainter, QPainterPath, QPen, QColor, QFont
        from PySide2.QtWidgets import (QApplication, QMainWindow, QTabBar, QStackedWidget, QWidget,
            QHBoxLayout, QVBoxLayout, QAbstractButton, QLineEdit, QFileDialog, QCompleter,
            QMenu, QMessageBox, QShortcut, QToolBar, QToolButton, QInputDialog)
        from PySide2.QtNetwork import QNetworkAccessManager, QNetworkRequest
        from PySide2.QtWebEngineWidgets import QWebEngineProfile, QWebEnginePage, QWebEngineSettings, QWebEngineView
        from PySide2.QtWebEngineCore import QWebEngineUrlRequestInterceptor
        QT6 = False
    except ImportError:
        import traceback
        _fatal(traceback.format_exc())
        sys.exit(1)

# --- Modo ligero: se activa solo en equipos de 2 núcleos o menos (Core 2 Duo) ---
LIGERO = (os.cpu_count() or 2) <= 2
if os.environ.get("VELTIK_LIGERO") in ("0", "1"):
    LIGERO = os.environ["VELTIK_LIGERO"] == "1"
_flags = []
if LIGERO:
    _flags += ["--enable-low-end-device-mode", "--renderer-process-limit=2", "--disable-smooth-scrolling"]
if os.environ.get("VELTIK_SIN_GPU") == "1":
    _flags.append("--disable-gpu")
if _flags:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " " + " ".join(_flags)).strip()
if MAC:
    os.environ.setdefault("QT_MAC_WANTS_LAYER", "1")

FUENTE = "Helvetica Neue" if MAC else "Segoe UI"

INICIO = "https://veltik.dpdns.org"
GOOGLE = "https://www.google.com"
JUEGOS = "https://velticplay.netlify.app/"
BASE = os.path.expanduser("~/Library/Application Support") if MAC else os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
DATOS = os.path.join(BASE, "VeltikDatos")
ROJO = "#E11D48"
ESTILO = """
QMainWindow,#fondo{background:#09090b}
#barra{background:#18181b}
QLineEdit{background:transparent;color:#fafafa;border:0;padding:0 14px;font:14px 'Segoe UI';selection-background-color:#E11D48}
QTabBar{background:#09090b;qproperty-drawBase:0}
QTabBar::tab{background:transparent;color:#8b8b94;width:180px;height:30px;padding:0 8px 0 12px;margin:7px 3px;border:1px solid transparent;border-radius:11px;font:12px 'Segoe UI'}
QTabBar::tab:hover{background:#18181b;color:#e4e4e7}
QTabBar::tab:selected{background:#27272a;color:#fff;border:1px solid #3f3f46}
QStatusBar{background:#18181b;color:#aaa}
#marcadores{background:#18181b;border:0;padding:0 12px 6px 12px;spacing:4px}
#marcadores QToolButton{background:transparent;color:#e4e4e7;border:0;border-radius:8px;padding:4px 10px;font:12px 'Segoe UI'}
#marcadores QToolButton:hover{background:#27272a}
"""

BUSCADORES = {
    "Google": (GOOGLE, "https://www.google.com/search?q="),
    "Yahoo": ("https://search.yahoo.com", "https://search.yahoo.com/search?p="),
    "Bing": ("https://www.bing.com", "https://www.bing.com/search?q="),
    "DuckDuckGo": ("https://duckduckgo.com", "https://duckduckgo.com/?q="),
}
AJUSTES = {"claro": False, "buscador": "Google", "anuncios": True,
           "perfil": "Principal", "perfiles": {"Principal": "principal"}, "borrar": []}
MENU = ("QMenu{background:#18181b;color:#eee;border:1px solid #3f3f46;padding:6px}"
        "QMenu::item{padding:8px 28px}QMenu::item:selected{background:#E11D48;color:white}")

# --- Perfiles: cada uno tiene sus propias cookies, sesiones, caché y marcadores ---
def rutas_perfil(ident):
    if ident == "principal":  # el perfil de siempre: conserva los datos que ya existían
        return os.path.join(DATOS, "perfil"), os.path.join(DATOS, "cache"), "veltik"
    base = os.path.join(DATOS, "perfiles", ident)
    return os.path.join(base, "datos"), os.path.join(base, "cache"), "veltik-" + ident

def id_perfil():
    return AJUSTES["perfiles"][AJUSTES["perfil"]]

MARCADORES = {}

def cargar_marcadores():
    try:
        with open(os.path.join(DATOS, "marcadores.json"), encoding="utf-8") as f:
            MARCADORES.update(json.load(f))
    except (OSError, ValueError):
        pass

def guardar_marcadores():
    os.makedirs(DATOS, exist_ok=True)
    with open(os.path.join(DATOS, "marcadores.json"), "w", encoding="utf-8") as f:
        json.dump(MARCADORES, f, ensure_ascii=False)

def mis_marcadores():
    return MARCADORES.setdefault(id_perfil(), [])
CLARO = {"#09090b": "#e4e4e7", "#121214": "#ededf0", "#18181b": "#ffffff", "#27272a": "#f4f4f5",
         "#3f3f46": "#d4d4d8", "#e4e4e7": "#27272a", "#fafafa": "#18181b", "#eee": "#18181b",
         "#ddd": "#27272a", "#fff": "#18181b", "#aaa": "#52525b", "#8b8b94": "#52525b",
         "#a1a1aa": "#52525b"}

ANUNCIOS = set("""
doubleclick.net googlesyndication.com googleadservices.com adservice.google.com 2mdn.net google-analytics.com
adnxs.com adsrvr.org advertising.com amazon-adsystem.com criteo.com criteo.net outbrain.com taboola.com
rubiconproject.com pubmatic.com openx.net casalemedia.com moatads.com scorecardresearch.com quantserve.com
adform.net smartadserver.com media.net yieldmo.com bidswitch.net 33across.com sharethrough.com teads.tv
adsafeprotected.com doubleverify.com zedo.com popads.net propellerads.com exoclick.com juicyads.com
trafficjunky.com adsterra.com revcontent.com mgid.com adcolony.com applovin.com unityads.unity3d.com
ads.yahoo.com adtechus.com serving-sys.com bluekai.com krxd.net lijit.com indexww.com triplelift.com
gumgum.com adition.com richaudience.com onetag-sys.com connatix.com vidazoo.com adinplay.com
ad-delivery.net ay.delivery a-ads.com adskeeper.com popcash.net hilltopads.net clickadu.com
admaven.com ad.gt adscale.de adhigh.net admixer.net yandexadexchange.net an.yandex.ru mc.yandex.ru
pagead2.googlesyndication.com tpc.googlesyndication.com securepubads.g.doubleclick.net
rlcdn.com demdex.net everesttech.net tapad.com bidr.io mathtag.com contextweb.com sovrn.com
""".split())

def es_anuncio(host):
    while host:
        if host in ANUNCIOS:
            return True
        host = host.partition(".")[2]
    return False

class Bloqueador(QWebEngineUrlRequestInterceptor):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.cuenta = 0

    def interceptRequest(self, info):
        if AJUSTES["anuncios"] and es_anuncio(info.requestUrl().host().lower()):
            info.block(True)
            self.cuenta += 1

def c(color):
    return CLARO.get(color, color) if AJUSTES["claro"] else color

def pintar(qss):
    return re.sub(r"#[0-9a-fA-F]{3,6}\b", lambda m: c(m[0]), qss).replace("Segoe UI", FUENTE)

def animar(padre, ms, al_cambiar, curva=QEasingCurve.OutCubic):
    a = QVariantAnimation(padre)
    a.setDuration(ms)
    a.setEasingCurve(curva)
    a.valueChanged.connect(al_cambiar)
    return a

def ir(a, desde, hasta):
    a.stop()
    a.setStartValue(float(desde))
    a.setEndValue(float(hasta))
    a.start()

ICONOS = {
    "atras": "M14 5 L7 12 L14 19", "adelante": "M10 5 L17 12 L10 19",
    "inicio": "M4 11 L12 4 L20 11 M6 10 V20 H18 V10", "mas": "M12 5 V19 M5 12 H19",
    "parar": "M6 6 L18 18 M18 6 L6 18",
    "descargas": "M12 4 V15 M7 10 L12 15 L17 10 M5 20 H19",
}

def trazo(nombre):
    p = QPainterPath()
    if nombre == "recargar":
        p.arcMoveTo(5, 5, 14, 14, 40)
        p.arcTo(5, 5, 14, 14, 40, 290)
        p.moveTo(18.5, 3.5); p.lineTo(17.5, 8.5); p.lineTo(12.8, 7.5)
        return p
    if nombre == "engranaje":
        p.addEllipse(QPointF(12, 12), 3, 3)
        p.addEllipse(QPointF(12, 12), 7, 7)
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
            p.moveTo(12 + 7 * dx, 12 + 7 * dy); p.lineTo(12 + 10 * dx, 12 + 10 * dy)
        return p
    if nombre == "estrella":
        for k in range(11):
            r = 9.5 if k % 2 == 0 else 4
            a = math.radians(-90 + 36 * k)
            punto = QPointF(12 + r * math.cos(a), 12.6 + r * math.sin(a))
            p.moveTo(punto) if k == 0 else p.lineTo(punto)
        return p
    if nombre == "joystick":
        p.addEllipse(8, 2.5, 8, 8)
        p.moveTo(12, 10.5); p.lineTo(12, 15)
        p.addRoundedRect(3.5, 15, 17, 6.5, 2.5, 2.5)
        return p
    partes = ICONOS[nombre].split()
    i = 0
    while i < len(partes):
        c, n = partes[i][0], float(partes[i][1:])
        if c in "ML":
            y = float(partes[i + 1]); i += 2
            p.moveTo(n, y) if c == "M" else p.lineTo(n, y)
        else:
            x, y = p.currentPosition().x(), p.currentPosition().y()
            p.lineTo(x, n) if c == "V" else p.lineTo(n, y)
            i += 1
    return p

class Boton(QAbstractButton):
    def __init__(self, icono, ayuda, accion):
        super().__init__()
        self.icono, self.h, self.giro = icono, 0.0, 0.0
        self.setFixedSize(36, 36)
        self.setAttribute(Qt.WA_MacShowFocusRect, False)
        self.setToolTip(ayuda)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda _=False: accion())
        self.hover = animar(self, 180, self.poner_h)
        self.rotar = animar(self, 500, self.poner_giro, QEasingCurve.InOutCubic)

    def poner_h(self, v):
        self.h = v; self.update()

    def poner_giro(self, v):
        self.giro = v; self.update()

    def enterEvent(self, e):
        ir(self.hover, self.h, 1)

    def leaveEvent(self, e):
        ir(self.hover, self.h, 0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, int(22 * self.h)) if AJUSTES["claro"] else QColor(255, 255, 255, int(28 * self.h)))
        p.drawEllipse(self.rect())
        p.translate(18, 18)
        k = 0.85 if self.isDown() else 1 + 0.12 * self.h
        p.scale(k * 0.85, k * 0.85)
        p.rotate(self.giro)
        p.translate(-12, -12)
        lleno = getattr(self, "lleno", False)
        p.setBrush(QColor(ROJO) if lleno else Qt.NoBrush)
        p.setPen(QPen(QColor(ROJO if lleno else c("#e4e4e7")), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(trazo(self.icono))
        if getattr(self, "punto", False):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ROJO))
            p.drawEllipse(QPointF(20, 4), 3.5, 3.5)

class BotonPerfil(Boton):
    """Círculo con la inicial del perfil activo."""
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, int(22 * self.h)) if AJUSTES["claro"] else QColor(255, 255, 255, int(28 * self.h)))
        p.drawEllipse(self.rect())
        k = 0.85 if self.isDown() else 1 + 0.08 * self.h
        circulo = QRectF(18 - 12 * k, 18 - 12 * k, 24 * k, 24 * k)
        p.setBrush(QColor(ROJO))
        p.drawEllipse(circulo)
        letra = QFont(FUENTE)
        letra.setPixelSize(12)
        letra.setBold(True)
        p.setFont(letra)
        p.setPen(QColor("#ffffff"))
        p.drawText(circulo, Qt.AlignCenter, AJUSTES["perfil"][:1].upper())

class Cerrar(Boton):
    def __init__(self, accion):
        super().__init__("parar", "Cerrar pestaña", accion)
        self.setFixedSize(20, 20)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = max(0.0, min(1.0, self.h))
        fondo = QColor(ROJO); fondo.setAlphaF(h)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawEllipse(self.rect())
        p.setPen(QPen(QColor("#ffffff" if h > 0.5 else c("#8b8b94")), 1.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(7, 7, 13, 13)
        p.drawLine(13, 7, 7, 13)

class Direccion(QLineEdit):
    def __init__(self):
        super().__init__(placeholderText="Buscar en Google o escribir una dirección")
        self.setFixedHeight(44)
        self.setAttribute(Qt.WA_MacShowFocusRect, False)
        self.setTextMargins(34, 0, 6, 0)
        self.f, self.url = 0.0, ""
        self.anim = animar(self, 250, self.poner)

        self.modelo = QStringListModel(self)
        self.lista = QCompleter(self.modelo, self)
        self.lista.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        self.estilo_lista = (
            "QListView{background:#18181b;color:#eee;border:1px solid #3f3f46;padding:6px;"
            "font:14px 'Segoe UI';outline:0}"
            "QListView::item{padding:8px 10px;border-radius:8px}"
            "QListView::item:hover,QListView::item:selected{background:#E11D48;color:white}")
        self.setCompleter(self.lista)
        self.lista.popup().setStyleSheet(pintar(self.estilo_lista))
        self.red = QNetworkAccessManager(self)
        self.red.finished.connect(self.sugerir)
        self.espera = QTimer(self, singleShot=True, interval=180)
        self.espera.timeout.connect(self.pedir)
        self.textEdited.connect(lambda _: self.espera.start())
        self.returnPressed.connect(self.espera.stop)

    def pedir(self):
        t = self.text().strip()
        if t and "://" not in t and AJUSTES["buscador"] == "Google":
            self.red.get(QNetworkRequest(QUrl(
                "https://suggestqueries.google.com/complete/search"
                "?client=firefox&hl=es&oe=utf-8&q=" + quote_plus(t))))

    def sugerir(self, r):
        try:
            consulta, opciones = json.loads(bytes(r.readAll()).decode("utf-8"))[:2]
        except (ValueError, TypeError):
            return
        finally:
            r.deleteLater()
        if self.hasFocus() and consulta == self.text().strip():
            self.modelo.setStringList(opciones[:6])
            self.lista.complete()

    def corta(self):
        return self.url.split("://", 1)[-1].removeprefix("www.").rstrip("/")

    def set_url(self, url):
        self.url = url
        self.setText(url if self.hasFocus() else self.corta())
        self.setCursorPosition(0)
        self.update()

    def poner(self, v):
        self.f = v; self.update()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        if e.reason() != Qt.PopupFocusReason:
            self.setText(self.url)
            self.setClearButtonEnabled(True)
            ir(self.anim, self.f, 1)
            QTimer.singleShot(0, self.selectAll)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.PopupFocusReason:
            self.espera.stop()
            self.setClearButtonEnabled(False)
            self.setText(self.corta())
            self.setCursorPosition(0)
            ir(self.anim, self.f, 0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = max(0.0, min(1.0, self.f))
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        halo = QColor(ROJO); halo.setAlphaF(0.25 * f)
        p.setPen(QPen(halo, 6))
        p.setBrush(QColor(c("#09090b" if f > 0.5 else "#27272a")))
        p.drawRoundedRect(r, 19, 19)
        borde = QColor(ROJO if f > 0.01 else c("#3f3f46"))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(borde, 1.5))
        p.drawRoundedRect(r, 19, 19)
        p.translate(16, self.height() / 2 - 8)
        p.setPen(QPen(QColor(c("#a1a1aa")), 1.7, Qt.SolidLine, Qt.RoundCap))
        if not self.hasFocus() and self.url.startswith("https://"):
            p.drawRoundedRect(QRectF(2, 7, 12, 9), 2, 2)
            p.drawArc(QRectF(4.5, 1, 7, 12), 0, 180 * 16)
        else:
            p.drawEllipse(QRectF(1, 1, 10, 10))
            p.drawLine(QPointF(10, 10), QPointF(15, 15))
        p.end()
        super().paintEvent(e)

class Progreso(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(3)
        self.v = 0.0
        self.anim = animar(self, 400, self.poner)

    def poner(self, v):
        self.v = v; self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(c("#18181b")))
        if 0 < self.v < 100:
            p.fillRect(0, 0, int(self.width() * self.v / 100), 3, QColor(ROJO))

def a_url(texto):
    t = texto.strip()
    if "://" in t:
        return QUrl(t)
    if " " not in t and ("." in t or t.startswith("localhost")):
        return QUrl("https://" + t)
    return QUrl(BUSCADORES[AJUSTES["buscador"]][1] + quote_plus(t))

class Vista(QWebEngineView):
    def __init__(self, ventana):
        super().__init__()
        self.ventana = ventana
        self.setPage(QWebEnginePage(ventana.perfil, self))
        self.page().fullScreenRequested.connect(ventana.pantalla_completa)

    def createWindow(self, _tipo):
        return self.ventana.nueva(None)

class Navegador(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Veltik")
        self.resize(1200, 760)
        self.bloqueador = Bloqueador(self)
        self.perfiles_qt = {}  # se guardan vivos: borrar un perfil con páginas abiertas cierra la app
        self.perfil = self.perfil_qt(id_perfil())

        self.tabs = QTabBar(documentMode=True, tabsClosable=False, movable=True,
                            expanding=False, elideMode=Qt.ElideRight)
        self.tabs.currentChanged.connect(self.cambiar)
        self.arriba = QWidget(objectName="fondo")
        fila = QHBoxLayout(self.arriba)
        fila.setContentsMargins(8, 0, 8, 0)
        fila.addWidget(self.tabs)
        fila.addWidget(Boton("mas", "Nueva pestaña (Ctrl+T)", lambda: self.nueva(BUSCADORES[AJUSTES["buscador"]][0])))
        fila.addStretch()

        self.barra = QWidget(objectName="barra")
        nav = QHBoxLayout(self.barra)
        nav.setContentsMargins(10, 6, 10, 4)
        nav.addWidget(Boton("atras", "Atrás", lambda: self.vista().back()))
        nav.addWidget(Boton("adelante", "Adelante", lambda: self.vista().forward()))
        self.recarga = Boton("recargar", "Recargar (F5)", self.recargar)
        nav.addWidget(self.recarga)
        nav.addWidget(Boton("joystick", "Juegos en Veltik", lambda: self.vista().load(QUrl(JUEGOS))))
        self.direccion = Direccion()
        self.direccion.returnPressed.connect(self.navegar)
        self.direccion.lista.activated[str].connect(
            lambda t: (self.vista().load(a_url(t)), self.vista().setFocus()))
        nav.addWidget(self.direccion)
        self.estrella = Boton("estrella", "Agregar a marcadores (⌘D)", self.alternar_marcador)
        nav.addWidget(self.estrella)
        self.descargas = []
        self.boton_descargas = Boton("descargas", "Descargas (⌥⌘L)", self.menu_descargas)
        nav.addWidget(self.boton_descargas)
        self.boton_perfil = BotonPerfil("mas", "Perfiles", self.menu_perfiles)
        nav.addWidget(self.boton_perfil)
        self.engranaje = Boton("engranaje", "Ajustes", self.ajustes)
        nav.addWidget(self.engranaje)

        self.marcadores = QToolBar(objectName="marcadores")
        self.marcadores.setMovable(False)
        self.marcadores.setFloatable(False)
        self.marcadores.setToolButtonStyle(Qt.ToolButtonTextOnly)

        self.progreso = Progreso()
        self.paginas = QStackedWidget()
        centro = QWidget(objectName="fondo")
        col = QVBoxLayout(centro)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        for w in (self.arriba, self.barra, self.marcadores, self.progreso, self.paginas):
            col.addWidget(w)
        self.setCentralWidget(centro)

        for tecla, accion in {
            "Ctrl+T": lambda: self.nueva(BUSCADORES[AJUSTES["buscador"]][0]),
            "Ctrl+W": lambda: self.cerrar(self.tabs.currentIndex()),
            "Ctrl+L": lambda: self.direccion.setFocus(),
            "Ctrl+D": lambda: self.alternar_marcador(),
            "Ctrl+Alt+L": lambda: self.menu_descargas(),
            "F5": lambda: self.vista().reload(),
            "Ctrl+R": lambda: self.vista().reload(),
            "Ctrl+[": lambda: self.vista().back(),
            "Ctrl+]": lambda: self.vista().forward(),
            "Alt+Left": lambda: self.vista().back(),
            "Alt+Right": lambda: self.vista().forward(),
            "Esc": lambda: self.vista().triggerPageAction(QWebEnginePage.ExitFullScreen),
        }.items():
            QShortcut(QKeySequence(tecla), self, activated=accion)

        self.aparecer = animar(self, 350, self.setWindowOpacity)
        self.refrescar_perfil()
        self.nueva(GOOGLE)

    # --- Perfiles ---
    def perfil_qt(self, ident):
        if ident not in self.perfiles_qt:
            datos, cache, clave = rutas_perfil(ident)
            pf = QWebEngineProfile(clave, QApplication.instance())
            pf.setPersistentStoragePath(datos)
            pf.setCachePath(cache)
            pf.settings().setAttribute(QWebEngineSettings.FullScreenSupportEnabled, True)
            pf.settings().setAttribute(QWebEngineSettings.ScrollAnimatorEnabled, not LIGERO)
            pf.downloadRequested.connect(self.descargar)
            pf.setUrlRequestInterceptor(self.bloqueador)
            self.perfiles_qt[ident] = pf
        return self.perfiles_qt[ident]

    def refrescar_perfil(self):
        nombre = AJUSTES["perfil"]
        self.setWindowTitle("Veltik" if nombre == "Principal" else f"Veltik — {nombre}")
        self.boton_perfil.setToolTip(f"Perfil: {nombre}")
        self.boton_perfil.update()
        self.pintar_marcadores()

    def menu_perfiles(self):
        m = QMenu(self)
        m.setStyleSheet(pintar(MENU))
        for nombre in AJUSTES["perfiles"]:
            a = m.addAction(nombre)
            a.setCheckable(True)
            a.setChecked(nombre == AJUSTES["perfil"])
            a.triggered.connect(lambda _, n=nombre: self.cambiar_perfil(n))
        m.addSeparator()
        m.addAction("Nuevo perfil…", self.nuevo_perfil)
        if AJUSTES["perfil"] != "Principal":
            m.addAction("Renombrar este perfil…", self.renombrar_perfil)
            m.addAction(f"Eliminar perfil «{AJUSTES['perfil']}»", self.eliminar_perfil)
        (m.exec if QT6 else m.exec_)(self.boton_perfil.mapToGlobal(self.boton_perfil.rect().bottomLeft()))

    def pedir_nombre(self, titulo, actual=""):
        nombre, ok = QInputDialog.getText(self, titulo, "Nombre del perfil:", QLineEdit.Normal, actual)
        nombre = nombre.strip()[:30]
        if not ok or not nombre or nombre == actual:
            return None
        if nombre.lower() in (n.lower() for n in AJUSTES["perfiles"]):
            QMessageBox.information(self, "Veltik", "Ya existe un perfil con ese nombre.")
            return None
        return nombre

    def nuevo_perfil(self):
        nombre = self.pedir_nombre("Nuevo perfil")
        if nombre:
            AJUSTES["perfiles"][nombre] = uuid.uuid4().hex[:12]
            self.cambiar_perfil(nombre)

    def renombrar_perfil(self):
        viejo = AJUSTES["perfil"]
        nombre = self.pedir_nombre("Renombrar perfil", viejo)
        if nombre:
            AJUSTES["perfiles"] = {(nombre if n == viejo else n): i for n, i in AJUSTES["perfiles"].items()}
            self.guardar("perfil", nombre)
            self.refrescar_perfil()

    def eliminar_perfil(self):
        nombre = AJUSTES["perfil"]
        if QMessageBox.question(self, "Eliminar perfil",
                f"Se van a borrar el perfil «{nombre}», sus cookies y sus marcadores. ¿Continuar?") != QMessageBox.Yes:
            return
        ident = AJUSTES["perfiles"][nombre]
        self.cambiar_perfil("Principal")
        del AJUSTES["perfiles"][nombre]
        MARCADORES.pop(ident, None)
        guardar_marcadores()
        AJUSTES["borrar"] = AJUSTES.get("borrar", []) + [ident]  # sus archivos se borran al volver a abrir Veltik
        self.guardar("borrar", AJUSTES["borrar"])
        self.statusBar().showMessage(f"Perfil «{nombre}» eliminado", 4000)

    def cambiar_perfil(self, nombre):
        if nombre == AJUSTES["perfil"] or nombre not in AJUSTES["perfiles"]:
            return
        while self.tabs.count():
            v = self.tabs.tabData(0)
            self.tabs.removeTab(0)
            self.paginas.removeWidget(v)
            v.deleteLater()
        self.guardar("perfil", nombre)
        self.perfil = self.perfil_qt(id_perfil())
        self.refrescar_perfil()
        self.nueva(GOOGLE)

    # --- Marcadores ---
    def alternar_marcador(self):
        v = self.vista()
        url = v.url().toString() if v else ""
        if not url.startswith(("http://", "https://")):
            return
        lista = mis_marcadores()
        existe = next((m for m in lista if m["url"] == url), None)
        if existe:
            lista.remove(existe)
            self.statusBar().showMessage("Quitado de marcadores", 3000)
        else:
            lista.append({"titulo": v.title() or url, "url": url})
            self.statusBar().showMessage("Agregado a marcadores", 3000)
        guardar_marcadores()
        self.pintar_marcadores()

    def quitar_marcador(self, m):
        if m in mis_marcadores():
            mis_marcadores().remove(m)
            guardar_marcadores()
            self.pintar_marcadores()

    def pintar_marcadores(self):
        self.marcadores.clear()
        for m in mis_marcadores():
            texto = m["titulo"] if len(m["titulo"]) <= 24 else m["titulo"][:23] + "…"
            a = self.marcadores.addAction(texto.replace("&", "&&"))
            a.setToolTip(m["url"])
            a.triggered.connect(lambda _=False, u=m["url"]: self.vista().load(QUrl(u)))
            boton = self.marcadores.widgetForAction(a)
            if boton:
                boton.setCursor(Qt.PointingHandCursor)
                boton.setContextMenuPolicy(Qt.CustomContextMenu)
                boton.customContextMenuRequested.connect(
                    lambda pos, b=boton, m=m: self.menu_marcador(b, pos, m))
        self.marcadores.setVisible(bool(mis_marcadores()) and not self.isFullScreen())
        v = self.vista()
        if v:
            self.marcar_estrella(v)

    def menu_marcador(self, boton, pos, m):
        menu = QMenu(self)
        menu.setStyleSheet(pintar(MENU))
        menu.addAction("Abrir en pestaña nueva", lambda: self.nueva(m["url"]))
        menu.addAction("Eliminar marcador", lambda: self.quitar_marcador(m))
        (menu.exec if QT6 else menu.exec_)(boton.mapToGlobal(pos))

    def marcar_estrella(self, v):
        url = v.url().toString()
        self.estrella.lleno = any(m["url"] == url for m in mis_marcadores())
        self.estrella.setToolTip("Quitar de marcadores (⌘D)" if self.estrella.lleno else "Agregar a marcadores (⌘D)")
        self.estrella.update()

    def mostrar(self):
        if not LIGERO:
            self.setWindowOpacity(0)
        self.show()
        self.raise_()
        self.activateWindow()
        if WIN:
            si = ctypes.c_int(0 if AJUSTES["claro"] else 1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(self.winId())), 20, ctypes.byref(si), 4)
        if not LIGERO:
            ir(self.aparecer, 0, 1)

    def ajustes(self):
        ir(self.engranaje.rotar, 0, 180)
        m = QMenu(self)
        m.setStyleSheet(pintar(MENU))
        claro = m.addAction("Modo claro")
        claro.setCheckable(True)
        claro.setChecked(AJUSTES["claro"])
        claro.triggered.connect(lambda si: self.guardar("claro", si))
        sub = m.addMenu("Buscador")
        for nombre in BUSCADORES:
            a = sub.addAction(nombre)
            a.setCheckable(True)
            a.setChecked(nombre == AJUSTES["buscador"])
            a.triggered.connect(lambda _, n=nombre: self.guardar("buscador", n))
        adb = m.addAction(f"Bloquear anuncios ({self.bloqueador.cuenta} bloqueados)")
        adb.setCheckable(True)
        adb.setChecked(AJUSTES["anuncios"])
        adb.triggered.connect(lambda si: (self.guardar("anuncios", si), self.vista().reload()))
        m.addSeparator()
        m.addAction("Borrar cookies y caché", self.limpiar)
        m.addAction("Desinstalar Veltik", self.desinstalar)
        (m.exec if QT6 else m.exec_)(self.engranaje.mapToGlobal(self.engranaje.rect().bottomLeft()))

    def guardar(self, clave, valor):
        AJUSTES[clave] = valor
        os.makedirs(DATOS, exist_ok=True)
        with open(os.path.join(DATOS, "ajustes.json"), "w", encoding="utf-8") as f:
            json.dump(AJUSTES, f)
        self.aplicar()

    def aplicar(self):
        QApplication.instance().setStyleSheet(pintar(ESTILO))
        self.direccion.lista.popup().setStyleSheet(pintar(self.direccion.estilo_lista))
        self.direccion.setPlaceholderText(f"Buscar en {AJUSTES['buscador']} o escribir una dirección")
        for i in range(self.paginas.count()):
            self.paginas.widget(i).page().setBackgroundColor(QColor(c("#09090b")))
        if WIN:
            v = ctypes.c_int(0 if AJUSTES["claro"] else 1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(self.winId())), 20, ctypes.byref(v), 4)
        self.update()

    def limpiar(self):
        self.perfil.cookieStore().deleteAllCookies()
        self.perfil.clearHttpCache()
        self.statusBar().showMessage("Cookies y caché borradas", 4000)

    def desinstalar_mac(self):
        app = os.path.abspath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
        if not (getattr(sys, "frozen", False) and app.endswith(".app")):
            return QMessageBox.information(self, "Veltik", "Solo funciona con Veltik instalado.")
        if QMessageBox.question(self, "Desinstalar Veltik",
                "Se va a quitar Veltik y sus datos. ¿Continuar?") != QMessageBox.Yes:
            return
        atajo = os.path.expanduser("~/Desktop/Veltik")
        orden = (f"sleep 2; osascript -e 'tell application \"Finder\" to delete POSIX file \"{app}\"';"
                 f" rm -rf \"{DATOS}\"; rm -f \"{atajo}\"")
        subprocess.Popen(["/bin/sh", "-c", orden], start_new_session=True)
        QApplication.quit()

    def desinstalar(self):
        if MAC:
            return self.desinstalar_mac()
        archivo = os.path.join(os.path.dirname(sys.executable), "codigo.txt")
        if not os.path.exists(archivo):
            return QMessageBox.information(self, "Veltik", "Solo funciona con Veltik instalado.")
        if QMessageBox.question(self, "Desinstalar Veltik",
                "Se va a quitar Veltik y sus datos. ¿Continuar?") != QMessageBox.Yes:
            return
        with open(archivo) as f:
            codigo = f.read().strip()
        subprocess.Popen(
            f'cmd /c ping -n 3 127.0.0.1 >nul & start /wait "" msiexec /x {codigo} && rd /s /q "{DATOS}"',
            creationflags=subprocess.CREATE_NO_WINDOW, cwd=os.environ.get("TEMP"))
        QApplication.quit()

    def vista(self):
        return self.tabs.tabData(self.tabs.currentIndex())

    def nueva(self, url):
        v = Vista(self)
        v.avance = 0
        v.page().setBackgroundColor(QColor(c("#09090b")))
        self.paginas.addWidget(v)
        i = self.tabs.addTab("Nueva pestaña")
        self.tabs.setTabData(i, v)
        boton_cerrar = Cerrar(lambda: self.cerrar(indice()))
        v.boton_cerrar = boton_cerrar  # referencia viva: si no, Python lo libera y Qt se cae
        self.tabs.setTabButton(i, QTabBar.RightSide, boton_cerrar)

        def indice():
            return next((n for n in range(self.tabs.count()) if self.tabs.tabData(n) is v), -1)

        def avanzar(n):
            v.avance = n
            if v is self.vista():
                self.estado_carga(v)

        v.titleChanged.connect(lambda t: self.tabs.setTabText(indice(), t))
        v.iconChanged.connect(lambda ic: self.tabs.setTabIcon(indice(), ic))
        v.urlChanged.connect(lambda _: v is self.vista() and self.poner_url(v))
        v.loadStarted.connect(lambda: avanzar(8))
        v.loadProgress.connect(avanzar)
        v.loadFinished.connect(lambda _: avanzar(100))
        self.tabs.setCurrentIndex(i)
        self.cambiar()
        if url:
            v.load(QUrl(url))
        return v

    def cambiar(self, *_):
        v = self.vista()
        if v:
            self.paginas.setCurrentWidget(v)
            self.poner_url(v)
            self.progreso.anim.stop()
            self.progreso.poner(v.avance)
            self.estado_carga(v)

    def poner_url(self, v):
        self.direccion.set_url(v.url().toString())
        self.marcar_estrella(v)

    def estado_carga(self, v):
        cargando = 0 < v.avance < 100
        icono = "parar" if cargando else "recargar"
        if self.recarga.icono != icono:
            self.recarga.icono = icono
            ir(self.recarga.rotar, -180, 0)
        if cargando:
            ir(self.progreso.anim, min(self.progreso.v, v.avance), v.avance)
        else:
            self.progreso.anim.stop()
            self.progreso.poner(v.avance)

    def recargar(self):
        v = self.vista()
        v.stop() if self.recarga.icono == "parar" else v.reload()

    def navegar(self):
        self.vista().load(a_url(self.direccion.text()))
        self.vista().setFocus()

    def cerrar(self, i):
        if self.tabs.count() == 1:
            return self.close()
        v = self.tabs.tabData(i)
        self.tabs.removeTab(i)
        self.paginas.removeWidget(v)
        v.deleteLater()

    def descargar(self, d):
        nombre = d.downloadFileName() if QT6 else os.path.basename(d.path())
        base = os.path.join(os.path.expanduser("~"), "Downloads", nombre)
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar archivo", base)
        if not ruta:
            return d.cancel()
        self.descargas.insert(0, {"d": d, "ruta": ruta, "nombre": os.path.basename(ruta)})
        fin = lambda *_: (self.statusBar().showMessage("Descarga terminada", 5000), self.estado_descargas())
        if QT6:
            d.setDownloadDirectory(os.path.dirname(ruta))
            d.setDownloadFileName(os.path.basename(ruta))
            d.isFinishedChanged.connect(fin)
        else:
            d.setPath(ruta)
            d.finished.connect(fin)
        d.accept()
        self.statusBar().showMessage("Descargando…", 3000)
        self.estado_descargas()
        ir(self.boton_descargas.hover, 1, 0)

    # --- Descargas ---
    def estado(self, d):
        e, tipo = d.state(), type(d)
        if e == tipo.DownloadCompleted:
            return "listo"
        if e in (tipo.DownloadCancelled, tipo.DownloadInterrupted):
            return "cancelada"
        return "bajando"

    def estado_descargas(self):
        self.boton_descargas.punto = any(self.estado(x["d"]) == "bajando" for x in self.descargas)
        self.boton_descargas.update()

    def menu_descargas(self):
        self.estado_descargas()
        m = QMenu(self)
        m.setStyleSheet(pintar(MENU))
        if not self.descargas:
            m.addAction("No hay descargas todavía").setEnabled(False)
        for x in self.descargas[:15]:
            d, estado = x["d"], self.estado(x["d"])
            if estado == "listo":
                texto = "✓  " + x["nombre"]
            elif estado == "cancelada":
                texto = "✕  " + x["nombre"] + " (cancelada)"
            else:
                total, hecho = d.totalBytes(), d.receivedBytes()
                texto = "↓  " + x["nombre"] + (f" ({hecho * 100 // total}%)" if total > 0 else f" ({hecho // 1048576} MB)")
            sub = m.addMenu(texto)
            sub.setStyleSheet(pintar(MENU))
            existe = os.path.exists(x["ruta"])
            if estado == "listo" and existe:
                sub.addAction("Abrir", lambda r=x["ruta"]: subprocess.Popen(["open", r]))
            if existe:
                sub.addAction("Mostrar en Finder", lambda r=x["ruta"]: subprocess.Popen(["open", "-R", r]))
            if estado == "bajando":
                sub.addAction("Cancelar descarga", lambda d=d: (d.cancel(), self.estado_descargas()))
            if estado != "bajando":
                sub.addAction("Quitar de la lista", lambda x=x: self.descargas.remove(x))
        m.addSeparator()
        m.addAction("Abrir carpeta Descargas",
                    lambda: subprocess.Popen(["open", os.path.join(os.path.expanduser("~"), "Downloads")]))
        if any(self.estado(x["d"]) != "bajando" for x in self.descargas):
            m.addAction("Limpiar terminadas", lambda: setattr(self, "descargas",
                        [x for x in self.descargas if self.estado(x["d"]) == "bajando"]))
        (m.exec if QT6 else m.exec_)(self.boton_descargas.mapToGlobal(self.boton_descargas.rect().bottomLeft()))

    def pantalla_completa(self, pedido):
        pedido.accept()
        si = pedido.toggleOn()
        self.barra.setVisible(not si)
        self.arriba.setVisible(not si)
        self.progreso.setVisible(not si)
        self.marcadores.setVisible(not si and bool(mis_marcadores()))
        self.showFullScreen() if si else self.showNormal()

def principal():
    if not QT6:
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("Veltik")
    try:
        with open(os.path.join(DATOS, "ajustes.json"), encoding="utf-8") as f:
            AJUSTES.update(json.load(f))
    except (OSError, ValueError):
        pass
    if AJUSTES["buscador"] not in BUSCADORES:
        AJUSTES["buscador"] = "Google"
    if not isinstance(AJUSTES.get("perfiles"), dict):
        AJUSTES["perfiles"] = {}
    AJUSTES["perfiles"].setdefault("Principal", "principal")
    if AJUSTES.get("perfil") not in AJUSTES["perfiles"]:
        AJUSTES["perfil"] = "Principal"
    for ident in AJUSTES.get("borrar") or []:
        if ident != "principal" and ident not in AJUSTES["perfiles"].values():
            shutil.rmtree(os.path.join(DATOS, "perfiles", ident), ignore_errors=True)
    AJUSTES["borrar"] = []
    cargar_marcadores()
    app.setStyleSheet(pintar(ESTILO))
    aqui = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    for carpeta in (getattr(sys, "_MEIPASS", aqui), aqui):
        icono = next((p for p in (os.path.join(carpeta, n) for n in ("icono.png", "icono.ico"))
                      if os.path.exists(p)), None)
        if icono:
            app.setWindowIcon(QIcon(icono))
            break
    ventana = Navegador()
    ventana.aplicar()
    ventana.mostrar()
    sys.exit(app.exec() if QT6 else app.exec_())


if __name__ == "__main__":
    import faulthandler, traceback
    try:
        os.makedirs(DATOS, exist_ok=True)
        faulthandler.enable(open(os.path.join(DATOS, "error.log"), "a"))
    except OSError:
        pass
    try:
        principal()
    except Exception:
        _fatal(traceback.format_exc())
        sys.exit(1)
