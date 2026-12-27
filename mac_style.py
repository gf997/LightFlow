"""Shared appearance tokens for the macOS window and its dialogs."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


AMBER = "#dc861c"


# Use the macOS UI family provided by Cocoa. The display name "SF Pro Text"
# isn't necessarily installed as an addressable font. Explicit SC fallback
# lets Qt match PingFang's Regular, Medium and Semibold faces independently.
def system_font(points=None, weight=QFont.Weight.Normal, *, tabular=False):
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    font.setFamilies(list(dict.fromkeys([*font.families(), "PingFang SC"])))
    if points is not None:
        font.setPointSizeF(points)
    font.setWeight(weight)
    if tabular:
        font.setFeature(QFont.Tag("tnum"), 1)
    return font


def label_font(role):
    if role == "Duration":
        return system_font(26, QFont.Weight.Medium, tabular=True)
    sizes = {
        "Day": (20, QFont.Weight.DemiBold),
        "Weekday": (13, QFont.Weight.Normal),
        "Habit": (19, QFont.Weight.DemiBold),
        "PaneTitle": (16, QFont.Weight.DemiBold),
        "Heading": (14, QFont.Weight.DemiBold),
        "Warm": (12, QFont.Weight.Normal),
        "MutedHint": (12, QFont.Weight.Normal),
    }
    return system_font(*sizes.get(role, (13, QFont.Weight.Normal)))


def dark():
    return QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def color(light, night):
    return night if dark() else light


def symbol(name, ink, size=16):
    icon = QIcon.fromTheme(name)
    if icon.isNull():
        return icon
    source = icon.pixmap(QSize(size * 3, size * 3), 1.0)
    pix = QPixmap(size * 3, size * 3)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.drawPixmap((pix.width() - source.width()) // 2, (pix.height() - source.height()) // 2, source)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(pix.rect(), QColor(ink))
    p.end()
    pix.setDevicePixelRatio(3)
    return QIcon(pix)


def mark(button, name, size=16, tint="normal"):
    button.glyph = name, size, tint
    refresh_symbol(button)


def refresh_symbol(button):
    name, size, tint = button.glyph
    ink = {
        "normal": color("#49494f", "#e3e3ea"),
        "charge": color("#ac580a", "#ffca8a"),
        "quiet": color("#73737a", "#b1b1b8"),
        "warm": color("#93551a", "#ffd99e"),
        "white": "#ffffff",
        "accent": accent(),
    }.get(tint, tint)
    button.setIconSize(QSize(size, size))
    button.setIcon(symbol(name, ink, size))


def accent():
    return QApplication.palette().accent().color().name()


def box(parent=None, margins=(0, 0, 0, 0), gap=0, vertical=False):
    layout = QVBoxLayout(parent) if vertical else QHBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return layout


def label(text="", style="MutedHint"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    widget.setFont(label_font(style))
    return widget


def button(text="", glyph="", tip="", action=None, style="Tool", size=16, tint="normal", height=28):
    b = QPushButton(text)
    b.setObjectName(style)
    b.setFixedHeight(height)
    b.setAutoDefault(False)
    if not text:
        b.setFixedWidth(max(height, 24))
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if action:
        b.clicked.connect(action)
    if glyph:
        mark(b, glyph, size, tint)
    return b


def rule():
    f = QFrame()
    f.setObjectName("Rule")
    f.setFixedHeight(1)
    return f


def sheet():
    base = color("#ffffff", "#202022")
    panel = color("#f1f2f5", "#2b2b2e")
    text = color("#202125", "#f3f3f6")
    hint = color("#707079", "#b3b3bb")
    separator = color("#dedfe4", "#444448")
    hover = color("rgba(0,0,0,0.06)", "rgba(255,255,255,0.10)")
    pressed = color("rgba(0,0,0,0.11)", "rgba(255,255,255,0.17)")
    fill = color("#ffffff", "#48484d")
    sel = accent()
    return f"""
    QWidget#RootContainer, QDialog {{ background: {base}; color:{text}; }}
    QLabel, QPushButton, QCheckBox, QLineEdit {{ color:{text}; }}
    QLabel {{ background:transparent; border:none; }}
    QWidget#RootContainer {{background:{color("#f5f6fa", "#202124")};}}
    QFrame#Rail {{background:{color("#f8f9fb", "#26272b")};border-right:1px solid {separator};}}
    QPushButton#ClockTab {{font-size:12pt; padding:0; border-radius:6px;}}
    QPushButton#ClockTab:checked {{background:{fill}; font-weight:500;}}
    QPushButton#ClockAction {{padding:0; border-radius:15px; color:white; background:#d97706; font-weight:600;}}
    QPushButton#ClockAction:hover {{background:#c96a05;}}
    QPushButton#ClockAction:pressed {{background:#b55e07;}}
    QPushButton#ClockReset {{background:{hover}; padding:0; border-radius:15px;}}
    QPushButton#ClockReset:hover {{background:{pressed};}}
    QFrame#RoundBadge {{background:{color("#f1f4f8","#394254")};border-radius:11px;}}
    QLabel#RoundNumber {{color:{color("#526078","#d3dded")};}}
    QLabel#Level {{background:{color("#e6ecf4", "#394254")};color:{color("#415573", "#d3dded")};border-radius:6px;padding:3px 7px;}}
    QFrame#Rule, QFrame#HDivider {{ background:{separator}; max-height:1px; }}
    QLabel#MutedHint, QLabel#PaneMeta {{color:{hint}; font-size:12pt;}}
    QLabel#Weekday {{color:{hint};}}
    QLabel#RingValue {{color:{color("#171d27", "#eff7ff")};}}
    QLabel#RingCaption,QLabel#Metric {{color:{color("#4d5c76", "#c4ccdf")};}}
    QFrame#HabitDivider {{background:{color("rgba(30,60,120,.12)", "rgba(255,255,255,.14)")};}}
    QPushButton {{ background:transparent; border:1px solid transparent; border-radius:8px; padding:0px 5px; }}
    QPushButton#Tool,QPushButton#Small,QPushButton#Expand {{padding:0;}}
    QPushButton#Small,QPushButton#Expand {{border-radius:7px;}}
    QPushButton#LevelList {{padding:0 4px;color:{color("#49586c", "#bcc6d5")};}}
    QPushButton#Quick {{font-size:12pt;}}
    QPushButton#Quick, QDialog QPushButton {{ background:{fill}; border:1px solid {separator}; padding:0 7px; min-height:24px; }}
    QDialog QPushButton {{padding:1px 11px;}}
    QPushButton#GhostLink, QPushButton#UndoLinkBtn {{font-size:12pt; color:{sel};padding:0 3px;}}
    QPushButton#RowDeleteBtn {{ font-size:18pt; padding:0; color:{hint}; }}
    QPushButton#SyncBtnErr {{color:{color("#b62a22", "#ff9489")};}}
    QPushButton:hover, QPushButton#Quick:hover, QDialog QPushButton:hover {{ background:{hover}; }}
    QPushButton:pressed, QPushButton#Quick:pressed {{ background:{pressed}; }}
    QPushButton#Quick {{background:{color("#e9ecf2", "#3d3e44")};border:none;}}
    QPushButton:focus {{border:1px solid {sel};}}
    QPushButton:disabled {{color:{hint};}}
    QPushButton#PrimaryBtn {{background:{sel};color:white; border:none; font-weight:500;}}
    QPushButton#PrimaryBtn:disabled {{background:{panel};color:{hint};}}
    QTabBar::tab {{ background:{panel}; color:{hint}; padding:6px 9px; border-radius:8px; margin:1px; font-size:13pt; }}
    QTabBar::tab:selected {{background:{sel}; color:white; font-weight:500;}}
    QFrame#Segments {{background:{hover};border-radius:8px;}}
    QPushButton#Segment {{font-size:12pt;padding:0 6px;border-radius:6px;}}
    QPushButton#Segment:checked {{background:{fill};font-weight:500;}}
    QLineEdit {{ background:{fill}; border:1px solid {separator}; padding:0 8px;min-height:28px; border-radius:8px; }}
    QLineEdit:focus {{border-color:{sel};}}
    QLineEdit#ChargeNote {{background:{color("rgba(255,255,255,0.88)", "#404149")};border:1px solid {color("#dde1eb", "#50515a")};border-radius:8px; padding:0 10px;}}
    QLineEdit#ChargeNote:focus {{border-color:{sel};}}
    QPushButton#Charge {{color:{color("#a85306", "#ffca8a")};font-weight:500;border-radius:8px;background:{color("#fcead6", "#533921")};}}
    QPushButton#Charge:hover {{background:{color("#ffe0b9", "#674528")};}}
    QPushButton#Charge:pressed {{background:{color("#ffd39e", "#5a5a8c")};}}
    QPushButton#ChargeDetail {{padding:0;}}
    QScrollArea, QScrollArea > QWidget > QWidget, QCalendarWidget, QCalendarWidget QTableView {{ background:transparent;border:none; outline:none;selection-background-color:transparent;}}
    QTextEdit#PaperEditor {{background:{color("#ffffff", "#2b2c30")}; color:{text}; border:none; padding:0;selection-background-color:{sel};selection-color:white;}}
    QScrollArea#PlanList QScrollBar:vertical {{width:7px; margin:0; background:transparent; border:none;}}
    QScrollArea#PlanList QScrollBar::handle:vertical {{min-height:24px; border-radius:3px; background:{color("#d4d7dd","#53555e")};}}
    QScrollArea#PlanList QScrollBar::sub-line:vertical, QScrollArea#PlanList QScrollBar::add-line:vertical {{height:0; border:none;}}
    QScrollArea#PlanList QScrollBar::sub-page:vertical, QScrollArea#PlanList QScrollBar::add-page:vertical {{background:transparent;}}
    QFrame#PlanHeader {{background:transparent; border-radius:7px;}}
    QFrame#PlanHeader[active="true"] {{background:{color("#fff5e8", "#473728")};}}
    QFrame#Timeline {{border:0; border-left:1px solid {color("#e1e4ea", "#52535a")};}}
    QTextEdit#PlanText, QTextEdit#LogText {{border:1px solid transparent; border-radius:4px; padding:1px 2px; background:transparent; color:{text};}}
    QTextEdit#LogText {{color:{color("#484e59","#d1d2d7")};}}
    QTextEdit#PlanText[done="true"] {{color:{hint};}}
    QTextEdit#PlanText:focus, QTextEdit#LogText:focus {{border-color:{AMBER};}}
    QPushButton#PlanTool, QPushButton#LogTime, QPushButton#LogCount {{padding:0; color:{color("#818692", "#aaacb4")}; border:none; border-radius:5px;}}
    QPushButton#LogCount {{font-size:11pt;padding:0 3px; background:{hover};}}
    QPushButton#LogTime:hover, QPushButton#PlanTool:hover, QPushButton#LogCount:hover {{background:{hover}; color:{text};}}
    QLineEdit#NewPlan, QLineEdit#QuickLog {{border:1px solid transparent; background:transparent; padding:0 4px; border-radius:6px;}}
    QLineEdit#NewPlan:focus, QLineEdit#InlineLog:focus {{border:1px solid {AMBER};}}
    QFrame#QuickLogBox {{background:{color("#fafbfc","#252629")}; border:1px solid {separator}; border-radius:10px;}}
    QFrame#QuickLogBox[editing="true"] {{border-color:{AMBER};}}
    QPushButton#TargetChip {{background:{color("#eceff3","#3c3f46")}; color:{color("#555d6b","#dadde6")}; border-radius:12px; font-size:12pt; padding:0 9px;}}
    QPushButton#TargetChip:hover {{background:{pressed};}}
    QSplitter::handle {{background:transparent;}}
    QSplitter::handle:hover {{background:{hover};border-radius:6px;}}
    QFrame#HistoryBanner {{background:{color("#fff2ce", "#4d3c27")};border-radius:9px;}}
    QProgressBar {{background:{separator};border:none;border-radius:2px;}}
    QProgressBar::chunk {{background:#97a5b6;border-radius:2px;}}
    """
