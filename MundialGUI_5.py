"""
ARCANO MISSION CONTROL - Ground Station Dashboard (Dual Theme: Dark Solar / Light Technical)
IASA 2026 | Misión CanSat/CubeSat
v3.3 — Sistema de temas mejorado: modo claro técnico + modo oscuro solar
"""

import sys
import time
import math
import random
import threading
import traceback
from datetime import datetime


from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QTabWidget,
    QTabBar,
    QComboBox,
    QPushButton,
    QTextEdit,
    QLineEdit,
    QSizePolicy,
    QSplitter,
    QMessageBox
)
from PyQt5.QtGui import (
    QPainter,
    QPen,
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QRadialGradient,
    QPainterPath,
    QTransform
)
from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF, pyqtSignal

import serial
import serial.tools.list_ports

# ─────────────────────────────────────────────────────────────────
#  PALETAS DE COLORES
# ─────────────────────────────────────────────────────────────────

# Tema oscuro (solar, alto contraste)
DARK_PALETTE = {
    "bg0":     "#0A0E17",
    "bg1":     "#111827",
    "bg2":     "#1F2937",
    "bg3":     "#374151",
    "teal":    "#00E5FF",
    "cyan":    "#00B4D8",
    "gold":    "#FFB703",
    "red":     "#FF4D4D",
    "blue_ch": "#3B82F6",
    "green":   "#10B981",
    "text_w":  "#F3F4F6",
    "text_g":  "#9CA3AF",
    "border":  "#374151",
    "danger_border": "#8B0000",
    "critical": "#FF8888",
    "earth":   "#5C4033",
}

# Tema claro técnico
LIGHT_PALETTE = {
    "bg0":     "#F2F5F9",
    "bg1":     "#FFFFFF",
    "bg2":     "#E9EDF2",
    "bg3":     "#DCE2EC",
    "teal":    "#1E3A8A",
    "cyan":    "#1E40AF",
    "gold":    "#B45309",
    "red":     "#991B1B",
    "blue_ch": "#3730A3",
    "green":   "#14532D",
    "text_w":  "#111827",
    "text_g":  "#4B5563",
    "border":  "#1E3A8A",
    "danger_border": "#7F1D1D",
    "critical": "#DC2626",
    "earth":   "#8B7355",
}

CURRENT_THEME = "dark"
CURRENT_PALETTE = DARK_PALETTE

def C(key):
    """Color seguro: si llega None o una llave inválida, no truena la GUI."""
    if key is None:
        return CURRENT_PALETTE.get("teal", "#00E5FF")
    return CURRENT_PALETTE.get(key, CURRENT_PALETTE.get("teal", "#00E5FF"))

# ─────────────────────────────────────────────────────────────────
#  FUENTES
# ─────────────────────────────────────────────────────────────────
FONT_DARK = "Segoe UI, Roboto, sans-serif"
FONT_LIGHT = "Inter, 'Segoe UI', Roboto, sans-serif"
FONT = FONT_DARK

# ─────────────────────────────────────────────────────────────────
#  LÍMITES DE VELOCIDAD
# ─────────────────────────────────────────────────────────────────
SPD_NOMINAL = 8.0
SPD_WARN    = 15.0
SPD_CRIT    = 25.0
SPD_MAX     = 60.0

def speed_color(v):
    if v <= SPD_NOMINAL: return C("green")
    if v <= SPD_WARN:    return C("gold")
    return C("red")

# ─────────────────────────────────────────────────────────────────
#  HELPERS DE ESTILO
# ─────────────────────────────────────────────────────────────────
def card_style(border=None):
    b = border or C("border")
    return f"""
        QFrame{{
            background:{C('bg1')};
            border-radius:12px;
            border:1px solid {b};
        }}
    """

def lbl(color, size=11, bold=False):
    w = "bold" if bold else "normal"
    return f"color:{color};font-family:{FONT};font-size:{size}px;font-weight:{w};"

def btn_style(fg, border):
    return f"""
        QPushButton{{
            background:{C('bg2')};
            color:{fg};
            border:1.5px solid {border};
            border-radius:8px;
            padding:7px 18px;
            font-family:{FONT};
            font-weight:bold;
            font-size:12px;
        }}
        QPushButton:hover{{
            background:{C('bg3')};
            border:1.5px solid {C('teal')};
        }}
        QPushButton:pressed{{
            background:{border};
            color:{C('bg1')};
        }}
        QPushButton:disabled{{
            background:{C('bg2')};
            color:{C('text_g')};
            border:1.5px solid {C('border')};
        }}
    """

# ─────────────────────────────────────────────────────────────────
#  WIDGETS PERSONALIZADOS
# ─────────────────────────────────────────────────────────────────

class LineGraph(QWidget):
    def __init__(self, color_key=None, unit="", max_pts=60, parent=None):
        super().__init__(parent)
        self.color_key = color_key or "teal"
        self.dynamic_color = None
        self.unit = unit
        self.data = []
        self.max_pts = max_pts
        self.setMinimumHeight(40)

    def push(self, v):
        try: self.data.append(float(v))
        except: return
        if len(self.data) > self.max_pts: self.data.pop(0)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor(C("bg2")))
        if len(self.data) < 2:
            p.setPen(QColor(C("text_g")))
            p.setFont(QFont(FONT, 9))
            p.drawText(0, 0, w, h, Qt.AlignCenter, "—")
            p.end()
            return
        mn, mx = min(self.data), max(self.data)
        rng = mx - mn or 1.0
        p.setPen(QPen(QColor(C("border")), 1))
        for i in range(1, 4):
            p.drawLine(0, int(h*i/4), w, int(h*i/4))
        pts = [QPointF(int(i/(len(self.data)-1)*(w-4))+2,
                       int((1-(v-mn)/rng)*(h-10))+5)
               for i,v in enumerate(self.data)]
        path = QPainterPath()
        path.moveTo(pts[0].x(), h)
        for pt in pts: path.lineTo(pt)
        path.lineTo(pts[-1].x(), h)
        path.closeSubpath()
        g = QLinearGradient(0,0,0,h)
        color = QColor(self.dynamic_color or C(self.color_key))
        ct = QColor(color)
        ct.setAlpha(80)
        cb = QColor(color)
        cb.setAlpha(10)
        g.setColorAt(0, ct)
        g.setColorAt(1, cb)
        p.fillPath(path, QBrush(g))
        pen = QPen(color, 2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        for i in range(len(pts)-1):
            p.drawLine(pts[i], pts[i+1])
        p.setPen(color)
        p.setFont(QFont(FONT, 9, QFont.Bold))
        p.drawText(w-90, 2, 88, 16,
                   Qt.AlignRight | Qt.AlignVCenter,
                   f"{self.data[-1]:.1f} {self.unit}")
        p.end()

    def refresh_style(self):
        self.update()


class SensorCard(QFrame):
    def __init__(self, title, unit, color_key, parent=None):
        super().__init__(parent)
        self.color_key = color_key
        self.title = title
        self.unit = unit
        self.setStyleSheet(card_style())
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)
        row = QHBoxLayout()
        self.dot = QLabel("●")
        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setStyleSheet(lbl(C("text_g"), 10, True))
        row.addWidget(self.dot)
        row.addWidget(self.title_lbl)
        row.addStretch()
        lay.addLayout(row)
        self.val = QLabel("—")
        self.val.setStyleSheet(f"color:{C(self.color_key)};font-family:{FONT};font-size:26px;font-weight:bold;")
        lay.addWidget(self.val)
        lay.addWidget(QLabel(unit, styleSheet=lbl(C("text_g"), 10)))
        self.graph = LineGraph(color_key=color_key, unit=unit)
        self.graph.setMinimumHeight(55)
        lay.addWidget(self.graph)

    def update_value(self, val, dyn_color=None):
        try:
            fv = float(val)
            self.val.setText(f"{fv:.2f}")
            col = dyn_color or C(self.color_key)
            self.val.setStyleSheet(f"color:{col};font-family:{FONT};font-size:26px;font-weight:bold;")
            # Mantener una llave de color válida siempre.
            # Si dyn_color existe, se usa como color temporal sin poner color_key=None.
            self.graph.dynamic_color = dyn_color
            self.graph.color_key = self.color_key
            self.graph.update()
            self.graph.push(fv)
        except:
            self.val.setText(str(val))

    def refresh_style(self):
        self.setStyleSheet(card_style())
        self.dot.setStyleSheet(f"color:{C(self.color_key)};font-size:8px;")
        self.title_lbl.setStyleSheet(lbl(C("text_g"), 10, True))
        self.val.setStyleSheet(f"color:{C(self.color_key)};font-family:{FONT};font-size:26px;font-weight:bold;")
        self.graph.dynamic_color = None
        self.graph.refresh_style()


class Speedometer(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.speed = 0.0
        self._blink = False
        self._bt = QTimer(self)
        self._bt.timeout.connect(self._flip_blink)
        self.setMinimumSize(220, 240)

    def set_speed(self, v):
        self.speed = max(0.0, min(SPD_MAX, float(v)))
        now_crit = self.speed > SPD_CRIT
        if now_crit and not self._bt.isActive():
            self._bt.start(400)
        elif not now_crit and self._bt.isActive():
            self._bt.stop()
            self._blink = False
        self.update()

    def _flip_blink(self):
        self._blink = not self._blink
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w/2, h/2 - 10
        R = min(w, h-30) * 0.42

        col = QColor(speed_color(self.speed))
        if self.speed > SPD_CRIT and self._blink:
            col = QColor(C("bg3"))

        # Fondo
        gr = QRadialGradient(cx, cy, R)
        gr.setColorAt(0, QColor(C("bg1")))
        gr.setColorAt(1, QColor(C("bg2")))
        p.setBrush(QBrush(gr))
        p.setPen(QPen(col, 1.5))
        p.drawEllipse(QPointF(cx, cy), R, R)

        ar = QRectF(cx-R+12, cy-R+12, (R-12)*2, (R-12)*2)

        # Fondo del arco
        p.setPen(QPen(QColor(C("border")), 14, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ar, 210*16, -240*16)

        # Zonas de color
        def zone(sv, ev, zc):
            sp = int((210 - sv/SPD_MAX*240)*16)
            sp2 = int(-(ev-sv)/SPD_MAX*240*16)
            p.setPen(QPen(QColor(zc), 5, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ar, sp, sp2)
        zone(0, SPD_NOMINAL, C("green"))
        zone(SPD_NOMINAL, SPD_WARN, C("gold"))
        zone(SPD_WARN, SPD_CRIT, C("red"))
        zone(SPD_CRIT, SPD_MAX, C("critical"))

        # Arco de progreso
        pct = self.speed / SPD_MAX
        span = int(-240*pct*16)
        pc = QColor(col)
        pc.setAlpha(160)
        p.setPen(QPen(pc, 14, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ar, 210*16, span)

        # Marcas
        for i in range(9):
            a = math.radians(210 - i/8*240)
            v = int(i/8*SPD_MAX)
            p.setPen(QPen(QColor(C("text_g")), 1.5))
            p.drawLine(QPointF(cx+(R-20)*math.cos(a), cy-(R-20)*math.sin(a)),
                       QPointF(cx+(R-8 )*math.cos(a), cy-(R-8 )*math.sin(a)))
            p.setFont(QFont(FONT, 7))
            p.drawText(int(cx+(R-34)*math.cos(a)-12), int(cy-(R-34)*math.sin(a)-7),
                       24, 14, Qt.AlignCenter, str(v))

        # Aguja
        a = math.radians(210 - pct*240)
        p.setPen(QPen(col, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy), QPointF(cx+(R-28)*math.cos(a), cy-(R-28)*math.sin(a)))
        p.setBrush(QBrush(col))
        p.setPen(QPen(QColor(C("bg0")), 2))
        p.drawEllipse(QPointF(cx, cy), 7, 7)

        # Valor digital
        p.setFont(QFont(FONT, 16, QFont.Bold))
        p.setPen(col)
        p.drawText(0, int(cy+R*0.32), w, 24, Qt.AlignCenter, f"{self.speed:.1f}")
        p.setFont(QFont(FONT, 8))
        p.setPen(QColor(C("text_g")))
        p.drawText(0, int(cy+R*0.50), w, 18, Qt.AlignCenter, "m/s")

        # Estado
        if self.speed <= SPD_NOMINAL:
            st, sc = "NOMINAL", C("green")
        elif self.speed <= SPD_WARN:
            st, sc = "ATENCIÓN", C("gold")
        elif self.speed <= SPD_CRIT:
            st, sc = "RÁPIDO", C("red")
        else:
            st, sc = "CRÍTICO !", C("critical")
        p.setFont(QFont(FONT, 9, QFont.Bold))
        p.setPen(QColor(sc))
        p.drawText(0, int(cy+R*0.66), w, 18, Qt.AlignCenter, st)
        p.end()


class IMUWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ax = self.ay = self.az = 0.0
        self.gx = self.gy = self.gz = 0.0
        self.roll = self.pitch = 0.0
        self.setMinimumSize(200, 200)

    def update_imu(self, ax, ay, az, gx, gy, gz):
        self.ax, self.ay, self.az = ax, ay, az
        self.gx, self.gy, self.gz = gx, gy, gz
        self.roll = math.degrees(math.atan2(ay, az))
        self.pitch = math.degrees(math.atan2(-ax, math.sqrt(ay**2+az**2)))
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w/2, h/2
        R = min(w, h)*0.38
        p.fillRect(0, 0, w, h, QColor(C("bg2")))
        p.setPen(QPen(QColor(C("border")), 1))
        p.setBrush(QBrush(QColor(C("bg1"))))
        p.drawEllipse(QPointF(cx, cy), R, R)
        rr = math.radians(self.roll)
        po = (self.pitch/90.0)*R
        p.save()
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), R, R)
        p.setClipPath(clip)
        p.fillRect(0, 0, w, h, QColor(C("bg2")))
        ep = QPainterPath()
        ep.addRect(QRectF(-R*2, po, R*4, R*3))
        t = QTransform()
        t.translate(cx, cy)
        t.rotate(-self.roll)
        t.translate(-cx, -cy)
        ep = t.map(ep)
        p.setBrush(QBrush(QColor(C("earth"))))
        p.setPen(Qt.NoPen)
        p.drawPath(ep)
        p.restore()
        p.save()
        p.setClipPath(clip)
        p.setPen(QPen(QColor(C("gold")), 2))
        hx1 = cx+R*math.cos(rr+math.pi/2)
        hy1 = cy+R*math.sin(rr+math.pi/2)+po*math.cos(rr)
        hx2 = cx-R*math.cos(rr+math.pi/2)
        hy2 = cy-R*math.sin(rr+math.pi/2)+po*math.cos(rr)
        p.drawLine(QPointF(hx1, hy1), QPointF(hx2, hy2))
        p.restore()
        p.setPen(QPen(QColor(C("teal")), 2))
        sz = 14
        p.drawLine(QPointF(cx-sz, cy), QPointF(cx-6, cy))
        p.drawLine(QPointF(cx+6, cy), QPointF(cx+sz, cy))
        p.drawLine(QPointF(cx, cy-sz), QPointF(cx, cy-6))
        p.drawLine(QPointF(cx, cy+6), QPointF(cx, cy+sz))
        p.setBrush(QBrush(QColor(C("teal"))))
        p.drawEllipse(QPointF(cx, cy), 3, 3)
        p.setPen(QPen(QColor(C("teal")), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)
        p.setFont(QFont(FONT, 8, QFont.Bold))
        p.setPen(QColor(C("text_w")))
        p.drawText(5, h-30, f"R: {self.roll:+.1f}°")
        p.drawText(5, h-15, f"P: {self.pitch:+.1f}°")
        p.setPen(QColor(C("teal")))
        p.drawText(w-85, h-30, f"Gz: {self.gz:+.1f}")
        p.drawText(w-85, h-15, f"Az: {self.az:+.2f}g")
        p.end()

# ─────────────────────────────────────────────────────────────────
#  SERIAL MANAGER
# ─────────────────────────────────────────────────────────────────
class SerialManager:
    def __init__(self, dashboard):
        self.dashboard = dashboard
        self.port = None
        self.thread = None
        self.running = False
        self.baudrate = 115200

    def available_ports(self):
        return [p.device for p in serial.tools.list_ports.comports()]

    def connect(self, port):
        self.disconnect()
        try:
            self.port = serial.Serial(port=port, baudrate=self.baudrate, timeout=1)
            self.running = True
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()
            self.dashboard.log(f"✔ LoRa conectado en {port} @ {self.baudrate} baud")
            return True
        except Exception as e:
            self.dashboard.log(f"✖ Error al conectar: {e}")
            return False

    def disconnect(self):
        if self.port and self.port.is_open:
            self.running = False
            if self.thread and self.thread.is_alive():
                self.thread.join(2)
            self.port.close()
            self.dashboard.log("⏻ LoRa desconectado")
            return True
        return False

    def send(self, text):
        if self.port and self.port.is_open:
            try:
                self.port.write((text.rstrip('\r\n') + '\r\n').encode('utf-8'))
                self.dashboard.log(f"→ {text}")
                return True
            except Exception as e:
                self.dashboard.log(f"✖ {e}")
        else:
            self.dashboard.log("⚠ Sin conexión serial activa")
        return False

    def _loop(self):
        buffer = ""
        while self.running and self.port and self.port.is_open:
            try:
                if self.port.in_waiting > 0:
                    raw = self.port.read(self.port.in_waiting).decode('utf-8', errors='ignore')
                    buffer += raw
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        if line:
                            self.dashboard.on_serial_data(line)
            except Exception as e:
                self.dashboard.log(f"⚠ Serial loop: {e}")
                time.sleep(0.1)


# ─────────────────────────────────────────────────────────────────
#  VENTANA PRINCIPAL
# ─────────────────────────────────────────────────────────────────
ROVER_ADDR = 1        # dirección LoRa (AT+ADDRESS) del rover
STATION_ADDR = 2      # dirección del módulo de la estación terrena


def dist_bearing(a, b):
    """Distancia (m) y rumbo (grados desde el norte) de a hacia b."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = (math.sin((la2 - la1) / 2) ** 2
         + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2)
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return 12742000 * math.asin(math.sqrt(h)), math.degrees(math.atan2(y, x)) % 360


class MapWidget(QWidget):
    """Mapa local sin internet: estación al centro, norte arriba."""
    def __init__(self):
        super().__init__()
        self.station = None
        self.trail = []
        self.setMinimumHeight(300)

    def add_fix(self, pos):
        self.trail = (self.trail + [pos])[-500:]
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 30
        if not self.station:
            p.setPen(QColor(C("text_g")))
            p.drawText(self.rect(), Qt.AlignCenter, "Fija la posición de la estación terrena")
            return
        pts = [dist_bearing(self.station, f) for f in self.trail]
        far = max([d for d, _ in pts] + [10])
        scale = next((m for m in (10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000)
                      if m >= far), far)
        p.setPen(QPen(QColor(C("border")), 1))
        for k in (0.25, 0.5, 0.75, 1):
            p.drawEllipse(c, r * k, r * k)
            p.drawText(QPointF(c.x() + 4, c.y() - r * k + 12), f"{scale * k:g} m")
        p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        p.setPen(QColor(C("text_w")))
        p.drawText(QPointF(c.x() - 4, c.y() - r - 8), "N")
        xy = [QPointF(c.x() + d / scale * r * math.sin(math.radians(b)),
                      c.y() - d / scale * r * math.cos(math.radians(b))) for d, b in pts]
        p.setPen(QPen(QColor(C("cyan")), 2))
        for a, b in zip(xy, xy[1:]):
            p.drawLine(a, b)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C("gold")))
        p.drawEllipse(c, 7, 7)
        if xy:
            p.setBrush(QColor(C("green")))
            p.drawEllipse(xy[-1], 7, 7)
            p.setPen(QColor(C("text_w")))
            p.drawText(xy[-1] + QPointF(10, -6), "ROVER")
        p.setPen(QColor(C("text_w")))
        p.drawText(c + QPointF(10, 18), "ESTACIÓN")


class CygniDashboard(QMainWindow):
    data_received = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("CYGNI MISSION CONTROL  |  IASA 2027  [DARK SOLAR]")
        self.resize(1600, 960)
        self.msg_count = 0
        self.uplink_locked = False
        self.log_path = f"telemetria_{datetime.now():%Y%m%d_%H%M%S}.csv"
        self.serial_mgr = SerialManager(self)
        self.data_received.connect(self._dispatch)
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)
        root.addWidget(self._build_header())
        root.addWidget(self._build_tabs(), 1)
        self.sim_timer = QTimer()
        self.sim_timer.timeout.connect(self._sim_tick)
        self.sim_active = False
        self._refresh_ports()
        self._ib = {'ax':0, 'ay':0, 'az':0, 'gx':0, 'gy':0, 'gz':0}
        self.set_theme("dark")

    # ---------------- tema y estilos ----------------
    def set_theme(self, theme):
        global CURRENT_THEME, CURRENT_PALETTE, FONT
        if theme not in ("dark", "light"):
            return
        if theme == CURRENT_THEME:
            return

        old_palette = CURRENT_PALETTE.copy()
        CURRENT_THEME = theme

        if theme == "dark":
            CURRENT_PALETTE = DARK_PALETTE
            FONT = FONT_DARK
            self.setWindowTitle("CYGNI MISSION CONTROL  |  IASA 2027  [DARK SOLAR]")
            self.theme_btn.setText("☀️")
            self.theme_btn.setToolTip("Cambiar a tema claro técnico")
        else:
            CURRENT_PALETTE = LIGHT_PALETTE
            FONT = FONT_LIGHT
            self.setWindowTitle("CYGNI MISSION CONTROL  |  IASA 2027  [LIGHT TECHNICAL]")
            self.theme_btn.setText("🌙")
            self.theme_btn.setToolTip("Cambiar a tema oscuro solar")

        QApplication.setFont(QFont(FONT.split(',')[0].strip(), 10))
        self._replace_existing_styles(old_palette, CURRENT_PALETTE)
        self._apply_global_style()

        # Refrescar widgets
        self.status_chip.setStyleSheet(self._status_chip_style())
        self.port_combo.setStyleSheet(self._combo_style())
        self.conn_btn.setStyleSheet(self._conn_btn_style())
        self.sim_btn.setStyleSheet(self._sim_btn_style())
        self.theme_btn.setStyleSheet(self._theme_btn_style())
        self.tabs.setStyleSheet(self._tabs_style())

        for card in [self.card_pres, self.card_temp, self.card_speed, self.card_alt]:
            card.refresh_style()
        self.imu_widget.update()
        self.speedometer.update()
        for axis in self.accel_graphs.values():
            axis.refresh_style()
        for axis in self.gyro_graphs.values():
            axis.refresh_style()
        self.console.setStyleSheet(self._console_style())
        self.cmd_input.setStyleSheet(self._cmd_input_style())
        self.msg_count_lbl.setStyleSheet(lbl(C("text_g"), 10))

        self.log(f"🎨 Tema cambiado a {theme.upper()} (colores y tipografía)")

    def _replace_existing_styles(self, old_pal, new_pal):
        replacements = {}
        for key in old_pal:
            old_color = old_pal[key]
            new_color = new_pal[key]
            if old_color != new_color:
                replacements[old_color] = new_color
        if not replacements:
            return
        for widget in self.findChildren(QWidget):
            ss = widget.styleSheet()
            if ss:
                new_ss = ss
                for old_col, new_col in replacements.items():
                    new_ss = new_ss.replace(old_col, new_col)
                if new_ss != ss:
                    widget.setStyleSheet(new_ss)

    def _toggle_theme(self):
        if CURRENT_THEME == "dark":
            self.set_theme("light")
        else:
            self.set_theme("dark")

    def _apply_global_style(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background-color: {C('bg0')};
                color: {C('text_w')};
                font-family: {FONT};
            }}
            QScrollBar:vertical {{
                background: {C('bg2')}; width: 8px; border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {C('border')}; border-radius: 4px; min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {C('teal')};
            }}
            QScrollBar:horizontal {{
                background: {C('bg2')}; height: 8px;
            }}
            QScrollBar::handle:horizontal {{
                background: {C('border')}; border-radius: 4px;
            }}
            QToolTip {{
                background: {C('bg1')}; color: {C('teal')};
                border: 1px solid {C('teal')}; font-size: 11px;
                font-family: {FONT};
            }}
            QMessageBox {{
                background-color: {C('bg1')};
                color: {C('text_w')};
            }}
            QMessageBox QLabel {{
                color: {C('text_w')};
            }}
            QMessageBox QPushButton {{
                background-color: {C('bg2')};
                color: {C('text_w')};
                border: 1px solid {C('border')};
                border-radius: 6px;
                padding: 5px 10px;
                font-family: {FONT};
            }}
            QMessageBox QPushButton:hover {{
                background-color: {C('bg3')};
                border-color: {C('teal')};
            }}
            QSplitter::handle {{
                background: {C('border')};
            }}
        """)

    def _status_chip_style(self):
        if self.serial_mgr.port and self.serial_mgr.port.is_open:
            return f"QLabel{{color:{C('green')};font-size:11px;font-weight:bold;padding:6px 14px;background:{C('bg2')};border-radius:14px;border:1px solid {C('green')}80;font-family:{FONT};}}"
        else:
            return f"QLabel{{color:{C('red')};font-size:11px;font-weight:bold;padding:6px 14px;background:{C('bg2')};border-radius:14px;border:1px solid {C('red')}80;font-family:{FONT};}}"

    def _combo_style(self):
        return f"""QComboBox{{background:{C('bg1')};color:{C('text_w')};border:1px solid {C('border')};
            border-radius:8px;padding:5px 10px;font-family:{FONT};font-size:11px;}}
            QComboBox:hover{{border:1px solid {C('teal')};}}
            QComboBox QAbstractItemView{{background:{C('bg1')};color:{C('text_w')};
            selection-background-color:{C('bg3')};font-family:{FONT};}}"""

    def _conn_btn_style(self):
        return f"""
            QPushButton{{
                background:{C('bg1')};color:{C('teal')};border:1.5px solid {C('teal')};
                border-radius:8px;padding:6px 14px;font-family:{FONT};font-weight:bold;font-size:11px;
            }}
            QPushButton:checked{{
                background:{C('teal')};color:{C('bg1')};
            }}
            QPushButton:hover{{
                border:1.5px solid {C('cyan')};
            }}
        """

    def _sim_btn_style(self):
        return f"""
            QPushButton{{
                background:{C('bg1')};color:{C('text_g')};border:1px solid {C('border')};
                border-radius:8px;padding:6px 10px;font-family:{FONT};font-size:10px;font-weight:bold;
            }}
            QPushButton:checked{{
                background:{C('gold')}20;color:{C('gold')};border:1px solid {C('gold')};
            }}
        """

    def _theme_btn_style(self):
        return f"""
            QPushButton{{
                background:{C('bg2')};color:{C('teal')};border:1px solid {C('border')};
                border-radius:8px;padding:6px 10px;font-family:{FONT};font-size:12px;font-weight:bold;
            }}
            QPushButton:hover{{
                background:{C('bg3')};border:1px solid {C('teal')};
            }}
        """

    def _tabs_style(self):
        return f"""
            QTabWidget::pane{{
                border:1px solid {C('border')};border-radius:12px;
                background:{C('bg1')};margin-top:4px;
            }}
            QTabBar::tab{{
                background:{C('bg2')};color:{C('text_g')};padding:10px 26px;min-width:160px;
                font-size:11px;font-weight:bold;font-family:{FONT};
                border-top-left-radius:8px;border-top-right-radius:8px;
                border:1px solid {C('border')};letter-spacing:1px;margin-right:3px;
            }}
            QTabBar::tab:selected{{
                background:{C('bg1')};color:{C('teal')};border-bottom:2px solid {C('teal')};
            }}
            QTabBar::tab:hover:!selected{{
                background:{C('bg3')};color:{C('cyan')};
            }}
        """

    def _console_style(self):
        return f"""
            QTextEdit{{
                background:{C('bg1')};color:{C('text_w')};border:1px solid {C('border')};
                border-radius:8px;font-family:{FONT};font-size:11px;padding:8px;
            }}
        """

    def _cmd_input_style(self):
        return f"""
            QLineEdit{{
                background:{C('bg1')};color:{C('text_w')};border:1px solid {C('teal')};
                border-radius:8px;padding:7px 12px;font-family:{FONT};font-size:11px;
            }}
            QLineEdit:focus{{border:1px solid {C('cyan')};}}
        """

    def _build_header(self):
        hdr = QFrame()
        hdr.setFixedHeight(68)
        hdr.setStyleSheet(f"QFrame{{background:{C('bg1')};border-radius:12px;border:1px solid {C('border')};}}")
        lay = QHBoxLayout(hdr)
        lay.setContentsMargins(18, 0, 18, 0)
        lay.setSpacing(18)

        logo = QLabel("⬡")
        logo.setFixedSize(46, 46)
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet(f"QLabel{{font-size:24px;color:{C('teal')};border:1.5px solid {C('teal')};border-radius:8px;background:{C('bg2')};font-family:{FONT};}}")

        tc = QVBoxLayout()
        tc.setSpacing(2)
        tc.addWidget(QLabel("ARCANO  MISSION  CONTROL", styleSheet=f"color:{C('teal')};font-size:17px;font-weight:bold;letter-spacing:3px;font-family:{FONT};"))
        tc.addWidget(QLabel("IASA 2026  ·  Ground Station  ·  v3.3  ·  DUAL THEME", styleSheet=f"color:{C('text_g')};font-size:9px;letter-spacing:2px;font-family:{FONT};"))

        lay.addWidget(logo)
        lay.addLayout(tc)
        lay.addStretch()

        self.status_chip = QLabel("● DESCONECTADO")
        self.status_chip.setStyleSheet(self._status_chip_style())

        cb_style = self._combo_style()
        self.port_combo = QComboBox()
        self.port_combo.setFixedWidth(160)
        self.port_combo.setStyleSheet(cb_style)
        baud_combo = QComboBox()
        baud_combo.addItems(["9600", "19200", "38400", "57600", "115200"])
        baud_combo.setCurrentText("115200")
        baud_combo.setFixedWidth(90)
        baud_combo.setStyleSheet(cb_style)
        baud_combo.currentTextChanged.connect(lambda v: setattr(self.serial_mgr, 'baudrate', int(v)))

        self.conn_btn = QPushButton("CONECTAR")
        self.conn_btn.setCheckable(True)
        self.conn_btn.setFixedWidth(110)
        self.conn_btn.setStyleSheet(self._conn_btn_style())
        self.conn_btn.toggled.connect(self._toggle_connection)

        ref_btn = QPushButton("↻")
        ref_btn.setFixedSize(32, 32)
        ref_btn.setToolTip("Actualizar puertos")
        ref_btn.setStyleSheet(f"QPushButton{{background:{C('bg2')};color:{C('text_g')};border:1px solid {C('border')};border-radius:8px;font-size:14px;font-family:{FONT};}}QPushButton:hover{{color:{C('teal')};border:1px solid {C('teal')};}}")
        ref_btn.clicked.connect(self._refresh_ports)

        self.sim_btn = QPushButton("SIM OFF")
        self.sim_btn.setCheckable(True)
        self.sim_btn.setFixedWidth(90)
        self.sim_btn.setStyleSheet(self._sim_btn_style())
        self.sim_btn.toggled.connect(self._toggle_sim)

        self.theme_btn = QPushButton("☀️")
        self.theme_btn.setFixedWidth(48)
        self.theme_btn.setToolTip("Cambiar a tema claro técnico")
        self.theme_btn.setStyleSheet(self._theme_btn_style())
        self.theme_btn.clicked.connect(self._toggle_theme)

        for w in [self.status_chip, QLabel("PORT:"), self.port_combo,
                  QLabel("BAUD:"), baud_combo, ref_btn, self.conn_btn, self.sim_btn, self.theme_btn]:
            lay.addWidget(w)
        return hdr

    def _build_tabs(self):
        self.tabs = QTabWidget()
        self.tabs.setTabBar(NoCloseTabBar())
        self.tabs.setTabsClosable(False)
        self.tabs.tabBar().setMovable(False)
        self.tabs.setStyleSheet(self._tabs_style())
        self.tabs.addTab(self._tab_telemetry(), "⬡  TELEMETRÍA")
        self.tabs.addTab(self._tab_map(),       "⬡  MAPA")
        self.tabs.addTab(self._tab_console(),   "⬡  CONSOLA")
        return self.tabs

    def _tab_telemetry(self):
        tab = QWidget()
        root = QVBoxLayout(tab)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)

        cr = QHBoxLayout()
        cr.setSpacing(12)
        self.card_pres  = SensorCard("PRESIÓN",     "hPa", "cyan")
        self.card_temp  = SensorCard("TEMPERATURA", "°C",  "red")
        self.card_speed = SensorCard("VELOCIDAD",   "m/s", "green")
        self.card_alt   = SensorCard("ALTITUD",     "m",   "teal")
        for c in [self.card_pres, self.card_temp, self.card_speed, self.card_alt]:
            cr.addWidget(c)
        root.addLayout(cr)

        bot = QHBoxLayout()
        bot.setSpacing(14)

        imu_f = QFrame()
        imu_f.setStyleSheet(card_style())
        il = QVBoxLayout(imu_f)
        il.setContentsMargins(14, 12, 14, 12)
        il.addWidget(QLabel("● IMU  —  HORIZONTE ARTIFICIAL", styleSheet=lbl(C("teal"),11,True)))
        self.imu_widget = IMUWidget()
        il.addWidget(self.imu_widget, 1)

        spd_f = QFrame()
        spd_f.setStyleSheet(card_style())
        sl = QVBoxLayout(spd_f)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(8)
        sl.addWidget(QLabel("● VELOCIDAD", styleSheet=lbl(C("gold"),11,True)))
        self.speedometer = Speedometer()
        sl.addWidget(self.speedometer, 1)

        leg = QFrame()
        leg.setStyleSheet(f"QFrame{{background:{C('bg2')};border-radius:8px;border:1px solid {C('border')};}}")
        ll = QHBoxLayout(leg)
        ll.setContentsMargins(10, 4, 10, 4)
        ll.setSpacing(12)
        for txt, col in [(f"≤{SPD_NOMINAL:.0f}  NOMINAL", C("green")),
                         (f"≤{SPD_WARN:.0f}  ATENCIÓN", C("gold")),
                         (f">{SPD_WARN:.0f}  CRÍTICO", C("red"))]:
            ll.addWidget(QLabel("●", styleSheet=f"color:{col};font-size:8px;"))
            ll.addWidget(QLabel(txt, styleSheet=lbl(col,9,True)))
        ll.addStretch()
        sl.addWidget(leg)

        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        bars_f = QFrame()
        bars_f.setStyleSheet(card_style())
        bl = QVBoxLayout(bars_f)
        bl.setContentsMargins(14, 12, 14, 12)
        bl.setSpacing(6)
        bl.addWidget(QLabel("● ACELERÓMETRO  &  GIROSCOPIO", styleSheet=lbl(C("text_g"),11,True)))
        self.accel_graphs = {}
        self.gyro_graphs = {}
        for axis, color_key in [("X", "red"), ("Y", "green"), ("Z", "cyan")]:
            for pref, store, unit in [("A", self.accel_graphs, "g"), ("G", self.gyro_graphs, "°/s")]:
                row = QHBoxLayout()
                row.setSpacing(6)
                la = QLabel(f"{pref}{axis}")
                la.setFixedWidth(22)
                la.setStyleSheet(lbl(C(color_key), 10, True))
                gr = LineGraph(color_key=color_key, unit=unit)
                gr.setMinimumHeight(22)
                row.addWidget(la)
                row.addWidget(gr, 1)
                bl.addLayout(row)
                store[axis] = gr
        bl.addStretch()

        right_col.addWidget(bars_f, 1)

        bot.addWidget(imu_f, 2)
        bot.addWidget(spd_f, 2)
        bot.addLayout(right_col, 3)
        root.addLayout(bot, 1)
        return tab

    def _tab_map(self):
        tab = QWidget()
        root = QVBoxLayout(tab)
        row = QHBoxLayout()
        self.lat_in = QLineEdit()
        self.lat_in.setPlaceholderText("Latitud estación")
        self.lon_in = QLineEdit()
        self.lon_in.setPlaceholderText("Longitud estación")
        fix = QPushButton("FIJAR ESTACIÓN")
        here = QPushButton("USAR POSICIÓN DEL ROVER")
        fix.clicked.connect(self._set_station)
        here.clicked.connect(self._station_from_rover)
        for w in (self.lat_in, self.lon_in, fix, here):
            row.addWidget(w)
        root.addLayout(row)
        cmds = QHBoxLayout()
        send = QPushButton("📡  ENVIAR ESTACIÓN AL ROVER")
        send.clicked.connect(self._send_home)
        cmds.addWidget(send)
        root.addLayout(cmds)
        self.home_lbl = QLabel("Rover: estación SIN confirmar")
        root.addWidget(self.home_lbl)
        self.map = MapWidget()
        root.addWidget(self.map, 1)
        self.nav_lbl = QLabel("Rover: sin posición GNSS")
        self.link_lbl = QLabel("Enlace LoRa: —")
        root.addWidget(self.nav_lbl)
        root.addWidget(self.link_lbl)
        return tab

    def _lora_send(self, data):
        if self.uplink_locked:
            self.log("⚠ Misión armada: la estación ya no transmite (RS-08)")
            return
        self.serial_mgr.send(f"AT+SEND={ROVER_ADDR},{len(data)},{data}")

    def _send_home(self):
        if not self.map.station:
            self.log("⚠ Primero fija la estación")
            return
        lat, lon = self.map.station
        self.home_lbl.setText("Rover: enviado, esperando confirmación…")
        self._lora_send(f"HOME:{lat:.6f}:{lon:.6f}")

    def _set_station(self):
        try:
            lat, lon = float(self.lat_in.text()), float(self.lon_in.text())
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
        except ValueError:
            self.log("⚠ Coordenadas no válidas (usa grados decimales)")
            return
        self.map.station = (lat, lon)
        self.uplink_locked = False
        self.home_lbl.setText("Rover: estación SIN confirmar")
        self.map.update()
        self._update_nav()

    def _station_from_rover(self):
        if not self.map.trail:
            self.log("⚠ Aún no hay posición del rover")
            return
        lat, lon = self.map.trail[-1]
        self.lat_in.setText(f"{lat:.6f}")
        self.lon_in.setText(f"{lon:.6f}")
        self._set_station()

    def _update_nav(self):
        if not self.map.trail:
            return
        lat, lon = self.map.trail[-1]
        txt = f"Rover: {lat:.6f}, {lon:.6f}"
        if self.map.station:
            d, b = dist_bearing(self.map.station, (lat, lon))
            txt += f"   |   Distancia: {d:.1f} m   |   Rumbo: {b:.0f}°"
        self.nav_lbl.setText(txt)

    def _tab_console(self):
        tab = QWidget()
        root = QVBoxLayout(tab)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)
        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("CONSOLA  SERIAL  —  LORA", styleSheet=lbl(C("teal"), 13, True)))
        hdr.addStretch()
        self.msg_count_lbl = QLabel("Mensajes: 0")
        self.msg_count_lbl.setStyleSheet(lbl(C("text_g"), 10))
        hdr.addWidget(self.msg_count_lbl)
        clr = QPushButton("LIMPIAR")
        clr.setFixedWidth(80)
        clr.setStyleSheet(btn_style(C("text_g"), C("border")))
        clr.clicked.connect(lambda: self.console.clear())
        hdr.addWidget(clr)
        root.addLayout(hdr)
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet(self._console_style())
        root.addWidget(self.console, 1)
        ir = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Escribir comando y Enter…")
        self.cmd_input.setStyleSheet(self._cmd_input_style())
        self.cmd_input.returnPressed.connect(self._send_cmd)
        sb = QPushButton("ENVIAR")
        sb.setFixedWidth(90)
        sb.setStyleSheet(btn_style(C("teal"), C("teal")))
        sb.clicked.connect(self._send_cmd)
        ir.addWidget(self.cmd_input, 1)
        ir.addWidget(sb)
        root.addLayout(ir)
        return tab

    # -------- Métodos de control --------
    def _refresh_ports(self):
        self.port_combo.clear()
        ports = self.serial_mgr.available_ports()
        for p in (ports if ports else ["Sin puertos"]):
            self.port_combo.addItem(p)

    def _toggle_connection(self, state):
        if state:
            port = self.port_combo.currentText()
            if "Sin" in port or not port:
                self.conn_btn.setChecked(False)
                self.log("⚠ Selecciona un puerto válido")
                return
            if self.serial_mgr.connect(port):
                self.conn_btn.setText("DESCONECTAR")
                self.status_chip.setText("● CONECTADO")
                self.status_chip.setStyleSheet(self._status_chip_style())
            else:
                self.conn_btn.setChecked(False)
        else:
            self.serial_mgr.disconnect()
            self.conn_btn.setText("CONECTAR")
            self.status_chip.setText("● DESCONECTADO")
            self.status_chip.setStyleSheet(self._status_chip_style())

    def _toggle_sim(self, state):
        self.sim_active = state
        if state:
            self.sim_btn.setText("SIM  ON")
            self._start_sim()
            self.sim_timer.start(200)
            self.log("▶ Simulación activada")
        else:
            self.sim_btn.setText("SIM OFF")
            self.sim_timer.stop()
            self.map.trail = []
            if self.sim_station:          # no dejar una estación ficticia
                self.map.station = None
            self.map.update()
            self.log("■ Simulación desactivada")

    def _start_sim(self):
        self.sim_station = self.map.station is None
        if self.sim_station:
            self.map.station = (19.0, -99.0)   # estación ficticia
        lat, lon = self.map.station
        dist = random.uniform(30, 80)          # metros desde la estación
        ang = random.uniform(0, 2 * math.pi)
        self.sim_pos = (lat + dist * math.cos(ang) / 111320,
                        lon + dist * math.sin(ang) / (111320 * math.cos(math.radians(lat))))
        self.map.trail = []

    def _send_cmd(self):
        txt = self.cmd_input.text().strip()
        if txt:
            if not txt.upper().startswith("AT"):
                txt = f"AT+SEND={ROVER_ADDR},{len(txt.encode())},{txt}"
            if self.uplink_locked:
                self.log("⚠ Misión armada: la estación ya no transmite (RS-08)")
                return
            self.serial_mgr.send(txt)
            self.cmd_input.clear()

    def on_serial_data(self, line):
        self.data_received.emit(line)

    def _dispatch(self, line):
        try:
            self.msg_count += 1
            self.msg_count_lbl.setText(f"Mensajes: {self.msg_count}")
            self.log(f"← {line}")

            if line.startswith("+RCV="):
                _, size, rest = line[5:].split(',', 2)
                size = int(size)
                line, tail = rest[:size], rest[size + 1:]
                self.link_lbl.setText("Enlace LoRa (RSSI, SNR): " + tail)

            if not self.sim_active:
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now().isoformat()},{line}\n")

            fields = {}
            for part in line.split(','):
                if ':' not in part:
                    continue
                k, v = part.split(':', 1)
                fields[k.strip().lower()] = v.strip()
                self._apply_telemetry(k.strip().lower(), v.strip())
            if 'homelat' in fields and 'homelon' in fields and self.map.station:
                lat, lon = self.map.station
                ok = (abs(float(fields['homelat']) - lat) < 2e-6
                      and abs(float(fields['homelon']) - lon) < 2e-6)
                self.uplink_locked = ok
                self.home_lbl.setText("Rover: estación CONFIRMADA ✔" if ok
                                      else "Rover: coordenadas distintas, reenviar")
            if 'state' in fields:
                names = ["esperando estación", "listo", "en vuelo",
                         "regresando", "detenido", "llegó"]
                i = int(fields['state'])
                if 0 <= i < len(names):
                    self.log(f"Estado del rover: {names[i]}")
            if 'lat' in fields and 'lon' in fields:
                pos = (float(fields['lat']), float(fields['lon']))
                if pos != (0.0, 0.0):
                    self.map.add_fix(pos)
                    self._update_nav()
        except Exception as e:
            self.log(f"⚠ Error en _dispatch: {e}")
            self.log(traceback.format_exc().splitlines()[-1])

    def _apply_telemetry(self, key, value):
        try:
            fv = float(value)
        except:
            return
        if key in ('pres', 'pressure'):
            self.card_pres.update_value(fv)
        elif key in ('temp', 'temperature'):
            self.card_temp.update_value(fv)
        elif key in ('speed', 'vel', 'vspd'):
            col = speed_color(fv)
            self.card_speed.update_value(fv, dyn_color=col)
            self.speedometer.set_speed(fv)
        elif key in ('alt', 'altitude'):
            self.card_alt.update_value(fv)
        elif key == 'ax':
            self._ib['ax'] = fv
        elif key == 'ay':
            self._ib['ay'] = fv
        elif key == 'az':
            self._ib['az'] = fv
        elif key == 'gx':
            self._ib['gx'] = fv
        elif key == 'gy':
            self._ib['gy'] = fv
        elif key == 'gz':
            self._ib['gz'] = fv
            self.imu_widget.update_imu(self._ib['ax'], self._ib['ay'], self._ib['az'],
                                       self._ib['gx'], self._ib['gy'], self._ib['gz'])
            for ax, v in zip(['X','Y','Z'], [self._ib['ax'], self._ib['ay'], self._ib['az']]):
                self.accel_graphs[ax].push(v)
            for ax, v in zip(['X','Y','Z'], [self._ib['gx'], self._ib['gy'], self._ib['gz']]):
                self.gyro_graphs[ax].push(v)
    def log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        if "✔" in msg:
            color = C("green")
        elif "✖" in msg or "⚠" in msg:
            color = C("red")
        elif "🔥" in msg:
            color = C("red")
        elif "←" in msg:
            color = C("cyan")
        elif "→" in msg:
            color = C("gold")
        else:
            color = C("text_g")
        self.console.append(
            f'<span style="color:{C("text_g")}">[{ts}]</span> '
            f'<span style="color:{color}">{msg}</span>')
        doc = self.console.document()
        if doc.blockCount() > 1000:
            c = self.console.textCursor()
            c.movePosition(c.Start)
            c.select(c.BlockUnderCursor)
            c.removeSelectedText()
            c.deleteChar()
        self.console.verticalScrollBar().setValue(self.console.verticalScrollBar().maximum())

    _sim_t = 0.0
    def _sim_tick(self):
        if not self.sim_active:
            return
        t = self._sim_t
        self.__class__._sim_t += 0.2
        dist, rumbo = dist_bearing(self.sim_pos, self.map.station)
        spd = 0.0
        if dist > 2.5:                                   # aún no llega
            spd = random.uniform(1.0, 1.8)               # m/s
            ang = math.radians(rumbo + random.uniform(-25, 25))
            paso = spd * 0.2                             # avance en 200 ms
            lat, lon = self.sim_pos
            self.sim_pos = (lat + paso * math.cos(ang) / 111320,
                            lon + paso * math.sin(ang) / (111320 * math.cos(math.radians(lat))))
        line = (f"pres:{780 + 0.3*math.sin(t*0.3):.2f},"
                f"temp:{22.0+3*math.sin(t*0.15):.2f},"
                f"speed:{spd:.2f},"
                f"alt:0.0,"
                f"ax:{0.1*math.sin(t*1.2):.4f},"
                f"ay:{0.1*math.cos(t*0.9):.4f},"
                f"az:{1.0+0.05*math.sin(t*2.0):.4f},"
                f"gx:{5*math.sin(t*0.5):.2f},"
                f"gy:{3*math.cos(t*0.7):.2f},"
                f"gz:{2*math.sin(t*0.4):.2f},"
                f"lat:{self.sim_pos[0]:.7f},"
                f"lon:{self.sim_pos[1]:.7f}")
        self._dispatch(line)

    def keyPressEvent(self, ev):
        if ev.modifiers() & Qt.ControlModifier and ev.key() in (Qt.Key_W, Qt.Key_F4):
            ev.ignore()
            return
        super().keyPressEvent(ev)

    def closeEvent(self, ev):
        self.sim_timer.stop()
        self.serial_mgr.disconnect()
        ev.accept()


class NoCloseTabBar(QTabBar):
    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            ev.ignore()
            return
        super().mouseReleaseEvent(ev)


class SafeApplication(QApplication):
    """QApplication que evita que errores de eventos Qt cierren toda la interfaz."""
    def notify(self, receiver, event):
        try:
            return super().notify(receiver, event)
        except Exception as e:
            try:
                print(f"[SAFE_QT] Error capturado: {e}", flush=True)
                traceback.print_exc()
            except Exception:
                pass
            return False


if __name__ == "__main__":
    app = SafeApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont(FONT, 10))
    win = CygniDashboard()
    win.show()
    sys.exit(app.exec_())
