# -*- coding: utf-8 -*-
"""Fluent 风格灯阵与紧凑单行太阳、月亮等级成就条。"""
import math

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from styles import LATIN_FONT_NAME, UI_FONT_NAME


def draw_lamp(painter: QPainter, center: QPointF, size: float, lit: bool, opacity: float = 1.0, scale: float = 1.0):
    painter.save()
    painter.translate(center)
    painter.scale(size / 128.0 * scale, size / 128.0 * scale)
    painter.translate(-64, -64)
    painter.setOpacity(opacity)

    tile = QColor("#fff7e3" if lit else "#f1f5f9")
    tile_edge = QColor("#e9d29a" if lit else "#d5dfe9")
    bulb = QColor("#f4c762" if lit else "#dce5ed")
    bulb_edge = QColor("#c99a3d" if lit else "#91a5b7")
    painter.setPen(QPen(tile_edge, 2))
    painter.setBrush(tile)
    painter.drawRoundedRect(QRectF(3, 3, 122, 122), 30, 30)

    path = QPainterPath()
    path.moveTo(64, 28)
    path.cubicTo(45.6, 28, 31, 42.4, 31, 60.5)
    path.cubicTo(31, 72.2, 37.2, 80.2, 45, 87.5)
    path.cubicTo(49, 91.2, 50.5, 94.8, 50.5, 99)
    path.lineTo(77.5, 99)
    path.cubicTo(77.5, 94.8, 79, 91.2, 83, 87.5)
    path.cubicTo(90.8, 80.2, 97, 72.2, 97, 60.5)
    path.cubicTo(97, 42.4, 82.4, 28, 64, 28)
    path.closeSubpath()
    painter.setPen(QPen(bulb_edge, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(bulb)
    painter.drawPath(path)

    painter.setPen(QPen(QColor("#ffeab0" if lit else "#f8fafc"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    highlight = QPainterPath()
    highlight.moveTo(46, 51)
    highlight.cubicTo(49, 44.5, 55, 40.5, 61.5, 39.5)
    painter.drawPath(highlight)

    painter.setPen(QPen(QColor("#fff3c9" if lit else "#f7fafc"), 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    filament = QPainterPath()
    filament.moveTo(52, 61)
    filament.lineTo(60, 69)
    filament.lineTo(68, 61)
    filament.lineTo(76, 69)
    painter.drawPath(filament)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#d5a448" if lit else "#a8b8c6"))
    painter.drawRoundedRect(QRectF(49, 102, 30, 7), 3.5, 3.5)
    painter.setBrush(QColor("#b98837" if lit else "#8fa3b4"))
    painter.drawRoundedRect(QRectF(54, 112, 20, 5), 2.5, 2.5)
    painter.restore()


def draw_sun(painter: QPainter, center: QPointF, radius: float, opacity: float = 1.0, scale: float = 1.0):
    painter.save()
    painter.translate(center)
    painter.scale(scale, scale)
    painter.setOpacity(opacity)
    painter.setPen(QPen(QColor("#d3a54a"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for index in range(8):
        angle = index * math.tau / 8
        painter.drawLine(
            QPointF(math.cos(angle) * radius * 1.25, math.sin(angle) * radius * 1.25),
            QPointF(math.cos(angle) * radius * 1.55, math.sin(angle) * radius * 1.55),
        )
    painter.setPen(QPen(QColor("#c99a3d"), 1))
    painter.setBrush(QColor("#f4c762"))
    painter.drawEllipse(QPointF(0, 0), radius, radius)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ffeab0"))
    painter.drawEllipse(QPointF(-radius * 0.22, -radius * 0.24), radius * 0.35, radius * 0.35)
    painter.restore()


def draw_moon(painter: QPainter, center: QPointF, radius: float, lit: bool, opacity: float = 1.0, scale: float = 1.0):
    painter.save()
    painter.translate(center)
    painter.scale(scale, scale)
    painter.setOpacity(opacity)
    outer = QPainterPath()
    outer.addEllipse(QPointF(0, 0), radius, radius)
    inner = QPainterPath()
    inner.addEllipse(QPointF(radius * 0.45, -radius * 0.2), radius * 0.88, radius * 0.88)
    painter.setPen(QPen(QColor("#818cf8" if lit else "#cbd5e1"), 0.8))
    painter.setBrush(QColor("#a5b4fc" if lit else "#e2e8f0"))
    painter.drawPath(outer.subtracted(inner))
    painter.restore()


class LampGridWidget(QWidget):
    clicked = pyqtSignal()
    LAMP_COUNT = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current = 0
        self._reveal_index = -1
        self._reveal_progress = 1.0
        self._complete_progress = 1.0
        self.setMinimumSize(180, 98)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reveal_anim = self._make_animation(400, self._on_reveal)
        self._complete_anim = self._make_animation(900, self._on_complete)

    def _make_animation(self, duration, slot):
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(slot)
        return animation

    def set_state(self, current_lamps: int, animate: bool = False):
        current = max(0, min(self.LAMP_COUNT - 1, int(current_lamps)))
        previous = self._current
        self._current = current
        if animate and current == 0 and previous == self.LAMP_COUNT - 1:
            self._complete_progress = 0.0
            self._complete_anim.start()
        elif animate and current > previous and current > 0:
            self._reveal_index = current - 1
            self._reveal_progress = 0.0
            self._reveal_anim.start()
        else:
            self._reveal_index = -1
            self._reveal_progress = 1.0
            self._complete_progress = 1.0
        self.update()

    def _on_reveal(self, value):
        self._reveal_progress = float(value)
        self.update()

    def _on_complete(self, value):
        self._complete_progress = float(value)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        columns, rows = 6, 5
        gap = 4.0 if h < 140 else 6.0
        margin_x = 4.0
        margin_y = 2.0 if h < 140 else 4.0
        avail_w = max(40.0, w - margin_x * 2 - gap * (columns - 1))
        avail_h = max(40.0, h - margin_y * 2 - gap * (rows - 1))
        cell = min(avail_w / columns, avail_h / rows, 38.0)
        size = cell * 0.94
        grid_w = columns * cell + (columns - 1) * gap
        grid_h = rows * cell + (rows - 1) * gap
        start_x = (w - grid_w) / 2.0
        start_y = (h - grid_h) / 2.0

        if self._complete_progress < 1.0:
            progress = self._complete_progress
            target = QPointF(w / 2, h / 2)
            for index in range(self.LAMP_COUNT):
                col, row = index % columns, index // columns
                start = QPointF(start_x + col * (cell + gap) + cell / 2.0, start_y + row * (cell + gap) + cell / 2.0)
                center = start + (target - start) * progress
                draw_lamp(painter, center, size, True, 1.0 - progress, 1.0 - progress * 0.4)
            return

        for index in range(self.LAMP_COUNT):
            col, row = index % columns, index // columns
            center = QPointF(start_x + col * (cell + gap) + cell / 2.0, start_y + row * (cell + gap) + cell / 2.0)
            if index < self._current:
                if index == self._reveal_index:
                    draw_lamp(painter, center, size, True, self._reveal_progress, 0.85 + 0.15 * self._reveal_progress)
                else:
                    draw_lamp(painter, center, size, True)
            else:
                draw_lamp(painter, center, size, False)


class AchievementWidget(QWidget):
    """单行紧凑成就条：太阳数 + 本轮月亮 + 本轮进度。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sun_count = 0
        self._moons = 0
        self._current_lamps = 0
        self._reveal_progress = 1.0
        self._merge_progress = 1.0
        self.setFixedHeight(34)
        self._reveal_anim = self._make_animation(400, self._on_reveal)
        self._merge_anim = self._make_animation(800, self._on_merge)

    def _make_animation(self, duration, slot):
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(slot)
        return animation

    def set_state(self, sun_count: int, moons: int, current_lamps: int = None, animate: bool = False):
        previous_suns = self._sun_count
        previous_moons = self._moons
        self._sun_count = max(0, int(sun_count))
        self._moons = max(0, min(2, int(moons)))
        if current_lamps is not None:
            self._current_lamps = max(0, min(30, int(current_lamps)))
        if animate and self._sun_count > previous_suns:
            self._reveal_progress = 1.0
            self._merge_progress = 0.0
            self._merge_anim.start()
        elif animate and self._moons > previous_moons:
            self._merge_progress = 1.0
            self._reveal_progress = 0.0
            self._reveal_anim.start()
        else:
            self._reveal_progress = 1.0
            self._merge_progress = 1.0
        self.update()

    def _on_reveal(self, value):
        self._reveal_progress = float(value)
        self.update()

    def _on_merge(self, value):
        self._merge_progress = float(value)
        self.update()

    def _draw_sun_count(self, painter, count, opacity=1.0, scale=1.0):
        cy = self.height() / 2.0
        draw_sun(painter, QPointF(18, cy), 7.5, opacity, scale)
        painter.setOpacity(opacity)
        painter.setFont(QFont(LATIN_FONT_NAME, 9, QFont.Weight.DemiBold))
        painter.setPen(QColor("#92400E" if count else "#94A3B8"))
        painter.drawText(QRectF(31, 0, 42, self.height()), Qt.AlignmentFlag.AlignVCenter, f"× {count}")
        painter.setOpacity(1.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cy = h / 2.0

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawRoundedRect(QRectF(0, 0, w, h), 8, 8)

        painter.setPen(QPen(QColor("#E2E8F0"), 1))
        painter.drawLine(72, 9, 72, h - 9)

        if self._merge_progress < 1.0:
            progress = self._merge_progress
            self._draw_sun_count(painter, max(0, self._sun_count - 1))
            target = QPointF(18, cy)
            for index in range(3):
                start = QPointF(92 + index * 20, cy)
                center = start + (target - start) * progress
                reveal = min(1.0, progress * 4) if index == 2 else 1.0
                draw_moon(painter, center, 7.5, True, (1.0 - progress) * reveal)
            self._draw_sun_count(painter, self._sun_count, progress, 0.8 + 0.2 * progress)
        else:
            self._draw_sun_count(painter, self._sun_count)
            for index in range(3):
                lit = index < self._moons
                if lit and index == self._moons - 1 and self._reveal_progress < 1.0:
                    draw_moon(painter, QPointF(92 + index * 20, cy), 7.5, True, self._reveal_progress, 0.8 + 0.2 * self._reveal_progress)
                else:
                    draw_moon(painter, QPointF(92 + index * 20, cy), 7.5, lit)

        painter.setFont(QFont(UI_FONT_NAME, 9, QFont.Weight.DemiBold))
        painter.setPen(QColor("#64748B"))
        painter.drawText(
            QRectF(0, 0, w - 10, h),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            f"{self._current_lamps} / 30 盏",
        )
