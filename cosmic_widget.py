# -*- coding: utf-8 -*-
"""Fluent 扁平风宇宙等级矢量图标与等级轨迹组件（与灯阵图标同源风格）。"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

from database import COSMIC_LEVELS
from lamp_widget import draw_moon, draw_sun


_TILE_PALETTE = {
    0: ("#F8FAFC", "#E2E8F0"),  # 未启程
    1: ("#FFF7ED", "#FED7AA"),  # 陨石
    2: ("#EEF2FF", "#C7D2FE"),  # 月亮
    3: ("#EFF6FF", "#BFDBFE"),  # 地球
    4: ("#FFF7E3", "#E9D29A"),  # 太阳
    5: ("#F5F3FF", "#DDD6FE"),  # 银河系
    6: ("#EEF2FF", "#C7D2FE"),  # 宇宙
    7: ("#F1F5F9", "#CBD5E1"),  # 黑洞
    8: ("#FDF4FF", "#F5D0FE"),  # 多元宇宙
}

# Foreground colors for the current level, in light and dark appearances.
_INK = (
    ("#526580", "#cad6ec"), ("#b5490b", "#ffb476"), ("#514acb", "#b7b7ff"),
    ("#006eae", "#70ceff"), ("#995900", "#ffd36a"), ("#7735c3", "#cda4ff"),
    ("#3f46c6", "#a5b4ff"), ("#6a435f", "#f2afc7"), ("#ab217b", "#ff96d8"),
)


def level_ink(level):
    dark = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return _INK[level][int(dark)]


def draw_cosmic_icon(
    painter: QPainter,
    center: QPointF,
    size: float,
    level: int,
    unlocked: bool = True,
    is_current: bool = False,
):
    """在圆角扁平牌内绘制 Lv.0~Lv.8 的宇宙等级矢量图标（128x128 归一化坐标系）。"""
    painter.save()
    painter.translate(center)
    painter.scale(size / 128.0, size / 128.0)
    painter.translate(-64, -64)

    if unlocked and level > 0:
        bg_hex, edge_hex = _TILE_PALETTE.get(level, ("#F8FAFC", "#E2E8F0"))
    else:
        bg_hex, edge_hex = ("#F4F7FA", "#E2E8F0")

    dark = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    if dark:
        bg_hex, edge_hex = "#39393e", "#49494d"
        if unlocked and level:
            bg_hex = QColor(level_ink(level)).darker(390)
            edge_hex = QColor(level_ink(level)).darker(200)
    if is_current:
        edge_color = QColor(level_ink(level))
        edge_width = 7
    else:
        edge_color = QColor(edge_hex)
        edge_width = 2.5

    painter.setPen(QPen(edge_color, edge_width))
    painter.setBrush(QColor(bg_hex))
    painter.drawRoundedRect(QRectF(4, 4, 120, 120), 30, 30)

    muted_fill = QColor("#656572" if dark else "#DCE5ED")
    muted_stroke = QColor("#a9a9b7" if dark else "#94A3B8")

    if level <= 0:
        # Lv.0 未启程：虚线轨道空圆
        pen = QPen(QColor("#CBD5E1"), 5, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(64, 64), 28, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#CBD5E1"))
        painter.drawEllipse(QPointF(64, 64), 7, 7)

    elif level == 1:
        # Lv.1 陨石：两条流星尾迹 + 暖橙陨石核
        tail_color = QColor("#FDBA74") if unlocked else QColor("#CBD5E1")
        painter.setPen(QPen(tail_color, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(30, 44), QPointF(54, 68))
        painter.drawLine(QPointF(44, 30), QPointF(66, 52))
        painter.drawLine(QPointF(28, 62), QPointF(46, 80))

        core_fill = QColor("#FB923C") if unlocked else muted_fill
        core_edge = QColor("#C2410C") if unlocked else muted_stroke
        painter.setPen(QPen(core_edge, 3))
        painter.setBrush(core_fill)
        painter.drawEllipse(QPointF(76, 76), 22, 22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFEDD5") if unlocked else QColor("#F8FAFC"))
        painter.drawEllipse(QPointF(70, 69), 6, 6)

    elif level == 2:
        # Lv.2 月亮：复用弯月矢量风格
        draw_moon(painter, QPointF(66, 66), 34, lit=unlocked, opacity=painter.opacity())

    elif level == 3:
        # Lv.3 地球：海蓝球体 + 翠绿大陆块
        ocean = QColor("#38BDF8") if unlocked else muted_fill
        rim = QColor("#0284C7") if unlocked else muted_stroke
        land = QColor("#34D399") if unlocked else QColor("#CBD5E1")

        clip = QPainterPath()
        clip.addEllipse(QPointF(64, 64), 34, 34)
        painter.save()
        painter.setClipPath(clip)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ocean)
        painter.drawEllipse(QPointF(64, 64), 34, 34)

        painter.setBrush(land)
        c1 = QPainterPath()
        c1.moveTo(36, 48)
        c1.cubicTo(48, 40, 62, 46, 58, 62)
        c1.cubicTo(55, 72, 42, 74, 34, 64)
        c1.closeSubpath()
        painter.drawPath(c1)

        c2 = QPainterPath()
        c2.moveTo(68, 42)
        c2.cubicTo(86, 40, 96, 54, 92, 72)
        c2.cubicTo(86, 84, 70, 82, 66, 68)
        c2.closeSubpath()
        painter.drawPath(c2)

        painter.drawEllipse(QPointF(58, 90), 12, 8)
        painter.restore()

        painter.setPen(QPen(rim, 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(64, 64), 34, 34)

    elif level == 4:
        # Lv.4 太阳：与努力点灯同款暖金太阳
        if unlocked:
            draw_sun(painter, QPointF(64, 64), 24, opacity=painter.opacity())
        else:
            painter.setPen(QPen(muted_stroke, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for i in range(8):
                ang = i * math.tau / 8
                painter.drawLine(
                    QPointF(64 + math.cos(ang) * 30, 64 + math.sin(ang) * 30),
                    QPointF(64 + math.cos(ang) * 38, 64 + math.sin(ang) * 38),
                )
            painter.setBrush(muted_fill)
            painter.drawEllipse(QPointF(64, 64), 24, 24)

    elif level == 5:
        # Lv.5 银河系：双旋臂星系 + 核心光点
        arm_main = QColor("#8B5CF6") if unlocked else muted_stroke
        arm_sub = QColor("#38BDF8") if unlocked else QColor("#CBD5E1")
        core = QColor("#FDE047") if unlocked else QColor("#F8FAFC")

        painter.save()
        painter.translate(64, 64)
        painter.rotate(-22)

        painter.setPen(QPen(arm_sub, 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        arc1 = QPainterPath()
        arc1.moveTo(-36, 4)
        arc1.cubicTo(-28, -24, 24, -22, 34, -2)
        painter.drawPath(arc1)

        painter.setPen(QPen(arm_main, 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arc2 = QPainterPath()
        arc2.moveTo(36, -4)
        arc2.cubicTo(28, 24, -24, 22, -34, 2)
        painter.drawPath(arc2)

        painter.setPen(QPen(arm_main, 2.5))
        painter.setBrush(core)
        painter.drawEllipse(QPointF(0, 0), 11, 8)
        painter.restore()

    elif level == 6:
        # Lv.6 宇宙：深邃星环 + 四角星芒
        bg_orb = QColor("#4F46E5") if unlocked else muted_fill
        rim = QColor("#3730A3") if unlocked else muted_stroke
        star = QColor("#FDE047") if unlocked else QColor("#F8FAFC")

        painter.setPen(QPen(rim, 3))
        painter.setBrush(bg_orb)
        painter.drawEllipse(QPointF(64, 64), 34, 34)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(star)
        spark = QPainterPath()
        spark.moveTo(64, 42)
        spark.quadTo(67, 61, 86, 64)
        spark.quadTo(67, 67, 64, 86)
        spark.quadTo(61, 67, 42, 64)
        spark.quadTo(61, 61, 64, 42)
        spark.closeSubpath()
        painter.drawPath(spark)

        painter.setBrush(QColor("#A5B4FC") if unlocked else QColor("#E2E8F0"))
        painter.drawEllipse(QPointF(47, 48), 3.5, 3.5)
        painter.drawEllipse(QPointF(81, 79), 3.0, 3.0)

    elif level == 7:
        # Lv.7 黑洞：深墨核 + 斜向橙金吸积盘
        ring_back = QColor("#F59E0B") if unlocked else muted_stroke
        core = QColor("#0F172A") if unlocked else muted_fill
        ring_front = QColor("#FBBF24") if unlocked else QColor("#CBD5E1")

        painter.save()
        painter.translate(64, 64)
        painter.rotate(-22)

        painter.setPen(QPen(ring_back, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(-40, -13, 80, 26), 0, 180 * 16)

        painter.setPen(QPen(QColor("#334155") if unlocked else muted_stroke, 2.5))
        painter.setBrush(core)
        painter.drawEllipse(QPointF(0, 0), 21, 21)

        painter.setPen(QPen(ring_front, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(-40, -13, 80, 26), 180 * 16, 180 * 16)
        painter.restore()

    else:
        # Lv.8 多元宇宙：三环交叠 + 中心光星
        c_blue = QColor("#3B82F6") if unlocked else muted_stroke
        c_purple = QColor("#A855F7") if unlocked else muted_stroke
        c_pink = QColor("#EC4899") if unlocked else QColor("#CBD5E1")

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(c_blue, 4.5))
        painter.drawEllipse(QPointF(54, 56), 21, 21)
        painter.setPen(QPen(c_purple, 4.5))
        painter.drawEllipse(QPointF(76, 56), 21, 21)
        painter.setPen(QPen(c_pink, 4.5))
        painter.drawEllipse(QPointF(65, 75), 21, 21)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FACC15") if unlocked else muted_fill)
        painter.drawEllipse(QPointF(65, 63), 6.5, 6.5)

    painter.restore()


class CosmicBadgeWidget(QWidget):
    """单个宇宙等级矢量微徽章。"""

    def __init__(self, size: int = 24, parent=None):
        super().__init__(parent)
        self._size = size
        self._level = 0
        self._unlocked = False
        self.setFixedSize(size, size)

    def set_level(self, level: int, unlocked: bool = True):
        self._level = max(0, min(8, int(level)))
        self._unlocked = bool(unlocked)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_cosmic_icon(
            painter,
            QPointF(self.width() / 2.0, self.height() / 2.0),
            min(self.width(), self.height()) - 1.0,
            self._level,
            unlocked=self._unlocked,
            is_current=False,
        )


class CosmicTrackWidget(QWidget):
    """8 个宇宙等级的横排圆角扁平矢量轨迹，自带每阶悬停提示。"""

    level_hovered = Signal(int)
    clicked = Signal()

    def __init__(self, parent=None, *, preview_locked=False):
        super().__init__(parent)
        self.preview_locked = preview_locked
        self._minutes = 0
        self._current_level = 0
        self.setFixedHeight(32)
        self.setMouseTracking(True)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        else:
            super().mouseReleaseEvent(event)

    def set_minutes(self, minutes: int, current_level: int):
        self._minutes = max(0, int(minutes))
        self._current_level = max(0, min(8, int(current_level)))
        self.update()

    def _tile_geometry(self):
        count = len(COSMIC_LEVELS) - 1  # Lv.1 ~ Lv.8
        w, h = self.width(), self.height()
        gap = 5.0
        size = min((w - gap * (count - 1)) / count, float(h) - 2.0, 29.0)
        total_w = count * size + (count - 1) * gap
        start_x = (w - total_w) / 2.0
        cy = h / 2.0
        return count, size, gap, start_x, cy

    def mouseMoveEvent(self, event):
        count, size, gap, start_x, _ = self._tile_geometry()
        x = event.position().x()
        tip = ""
        for idx in range(count):
            left = start_x + idx * (size + gap)
            if left <= x <= left + size:
                tier = COSMIC_LEVELS[idx + 1]
                unlocked = self._minutes >= tier["min_minutes"]
                status = "当前等级" if tier["level"] == self._current_level else ("已解锁" if unlocked else "未解锁")
                tip = f"Lv.{tier['level']} {tier['name']} · {tier['min_minutes']}m+ ({status})"
                break
        self.setToolTip(tip)
        super().mouseMoveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        count, size, gap, start_x, cy = self._tile_geometry()
        for idx in range(count):
            tier = COSMIC_LEVELS[idx + 1]
            cx = start_x + idx * (size + gap) + size / 2.0
            unlocked = self._minutes >= tier["min_minutes"]
            is_current = tier["level"] == self._current_level
            painter.setOpacity(0.52 if self.preview_locked and not unlocked else 1.0)
            draw_cosmic_icon(
                painter,
                QPointF(cx, cy),
                size,
                tier["level"],
                unlocked=unlocked or self.preview_locked,
                is_current=is_current,
            )
