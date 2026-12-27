"""Animated macOS habit controls. Only the model determines the target values."""

import re
from math import cos, sin, tau

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QFrame,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from mac_style import color, system_font


def reduced_motion():
    hints = QApplication.styleHints()
    access = hints.accessibility() if hasattr(hints, "accessibility") else None
    return hasattr(access, "motionPreference") and access.motionPreference().name == "ReducedMotion"


def transition(widget, ms):
    anim = QVariantAnimation(widget)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setDuration(ms)
    anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
    anim.valueChanged.connect(lambda _: widget.update())
    return anim


class RollingLabel(QLabel):
    """Keep the accessible text current while changed digits move through a clipped line."""

    def __init__(self, points=13, weight=QFont.Weight.Medium, role="Metric"):
        super().__init__()
        self.setObjectName(role)
        self.setFont(system_font(points, weight, tabular=True))
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.animation = transition(self, 360)
        self.value = None
        self.direction = 0
        self.previous = ""

    def set_value(self, value, text=None, *, change=None, animate=True):
        text = str(value) if text is None else text
        if text == self.text():
            self.value = value
            return
        old = self.text()
        delta = change if change is not None else value - (self.value or 0)
        self.value = value
        self.setText(text)
        if not (old and delta and animate and self.isVisible() and not reduced_motion()):
            self.animation.stop()
            self.direction = 0
            self.update()
            return
        # Reversing a click should unwind the existing transition from its current frame.
        reverse = self.animation.state() == QVariantAnimation.State.Running and self.previous == text
        start = self.animation.duration() - self.animation.currentTime() if reverse else 0
        self.animation.stop()
        self.previous = old
        self.direction = 1 if delta > 0 else -1
        self.animation.start()
        self.animation.setCurrentTime(start)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        fm = QFontMetricsF(self.font())
        height = fm.height()
        base = (self.height() + fm.ascent() - fm.descent()) / 2
        p.setClipRect(QRectF(0, (self.height() - height) / 2, self.width(), height))
        new = self.text()
        current = self.animation.state() == QVariantAnimation.State.Running
        t = self.animation.currentValue() if current else 1.0
        old = self.previous if current else new
        centered = self.alignment() & Qt.AlignmentFlag.AlignHCenter

        def origin(text):
            return (self.width() - fm.horizontalAdvance(text)) / 2 if centered else 0.0

        def draw(x, text, shift):
            p.setOpacity(1 - abs(shift) ** 1.4)
            p.drawText(QPointF(x, base + self.direction * shift * height), text)

        # Align digits at the units column, keeping labels still through carries.
        a, b = re.split(r"(\d+)", old), re.split(r"(\d+)", new)
        if a[::2] != b[::2]:
            draw(origin(old), old, -t)
            draw(origin(new), new, 1 - t)
        else:
            x = origin(old) * (1 - t) + origin(new) * t
            digit = fm.horizontalAdvance("0")
            for i, (before, after) in enumerate(zip(a, b)):
                if i % 2 == 0:
                    draw(x, after, 0)
                    x += fm.horizontalAdvance(after)
                    continue
                columns = max(len(before), len(after))
                width = digit * (len(before) * (1 - t) + len(after) * t)
                for j, (left, right) in enumerate(zip(before.rjust(columns), after.rjust(columns))):
                    pos = x + width - (columns - j) * digit
                    if left == right:
                        draw(pos, right, 0)
                    else:
                        draw(pos, left, -t)
                        draw(pos, right, 1 - t)
                x += width
        p.end()


class HabitCard(QFrame):
    """Rounded card with a fine edge and a soft bottom shadow."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -2.5)
        p.setPen(Qt.PenStyle.NoPen)
        for offset in (1, 2):
            p.setBrush(QColor("#080b1d38"))
            p.drawRoundedRect(rect.translated(0, offset), 15, 15)
        p.setBrush(QColor(color("#ffffff", "#2b2c30")))
        p.setPen(QPen(QColor(color("#dce0e7", "#414247")), 1))
        p.drawRoundedRect(rect, 15, 15)
        p.end()


class Meter:
    """Use the absolute total to preserve the direction of a rollover and its undo."""

    def init_meter(self, limit):
        self.limit = limit
        self.total = None
        self._current = 0
        self.start = 0.0
        self.animation = transition(self, 510)

    def set_total(self, total, animate):
        if total == self.total:
            return
        reverse_wrap = (
            self.animation.state() == QVariantAnimation.State.Running
            and self.wrap != 0
            and self.total - self.wrap == total
        )
        resume = self.animation.duration() - self.animation.currentTime() if reverse_wrap else 0
        self.start = self.fraction()
        old = self.total
        self.animation.stop()
        self.total = total
        self._current = total % self.limit
        self.wrap = 0
        if animate and old is not None and abs(total - old) == 1 and not reduced_motion():
            self.wrap = total // self.limit - old // self.limit
            if reverse_wrap and self.wrap > 0:
                self.start = (self.limit - 1) / self.limit
            self.animation.setDuration(680 if self.wrap else 470)
            self.animation.start()
            self.animation.setCurrentTime(resume)
        self.update()

    def fill_opacity(self):
        if self.animation.state() != QVariantAnimation.State.Running or not self.wrap:
            return 1.0
        t = self.animation.currentValue()
        return min(1.0, (1 - t if self.wrap > 0 else t) / 0.4)

    def fraction(self):
        finish = self._current / self.limit
        if self.animation.state() != QVariantAnimation.State.Running:
            return finish
        t = self.animation.currentValue()
        if self.wrap > 0:
            return self.start + (1 - self.start) * min(1, t * 2)
        if self.wrap < 0:
            return 1 + (finish - 1) * max(0, t - 0.5) * 2
        return self.start + (finish - self.start) * t


class ProgressRing(QAbstractButton, Meter):
    def __init__(self):
        super().__init__()
        self.init_meter(30)
        self.checked = False
        self.brightness = 0.0
        self.fade = transition(self, 780)
        self.fade.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.fade.valueChanged.connect(self._light)
        self.effect = transition(self, 1250)
        self.effect.setEasingCurve(QEasingCurve.Type.Linear)
        self.clicked.connect(lambda: self._celebrate("heart"))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.count = RollingLabel(31, QFont.Weight.DemiBold, "RingValue")
        self.goal = QLabel("/30")
        self.goal.setObjectName("RingCaption")
        self.goal.setFont(system_font(13, QFont.Weight.Medium, tabular=True))
        self.goal.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.round = RollingLabel(12, QFont.Weight.Medium, "RoundNumber")
        for label in (self.count, self.goal):
            label.setParent(self)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count.animation.valueChanged.connect(self._place_number)
        self.setFixedSize(124, 124)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        d = self.width()
        self.count.setFont(
            system_font(20 if d < 110 else 26 if d < 140 else 31, QFont.Weight.DemiBold, tabular=True)
        )
        self.goal.setFont(system_font(10 if d < 110 else 13, QFont.Weight.Medium, tabular=True))
        self._place_number()

    def _place_number(self):
        d = self.width()
        metrics = self.count.fontMetrics()
        n = metrics.horizontalAdvance(self.count.text()) + 2
        if self.count.animation.state() == QVariantAnimation.State.Running:
            previous = metrics.horizontalAdvance(self.count.previous) + 2
            n = round(previous + (n - previous) * self.count.animation.currentValue())
        goal = self.goal.sizeHint().width() + 2
        x = (d - n - goal) // 2
        self.count.setGeometry(0, round(d * 0.68) - 20, d - goal, 40)
        self.goal.setGeometry(x + n, round(d * 0.68) - (7 if d < 110 else 4), goal, 19)

    def display(self, stats, animate):
        total = stats["total_lamps"]
        delta = total - self.total if self.total is not None else 0
        self.set_total(total, animate)
        self._set_bulb(bool(stats["is_checked_on_date"]), animate, delta)
        self.count.set_value(self._current, change=delta, animate=animate)
        self._place_number()
        n = stats["round_index"]
        self.round.set_value(n, f"第 {n} 轮", animate=animate)
        tip = (
            f"本轮 {self._current} / 30 盏，累计 {total} 盏。"
            f"主打卡 {stats['base_checkins']} 天，充能奖励 {stats['bonus_lamps']} 盏。"
            "每 10 盏获得一个月亮，每 30 盏获得一个太阳。"
        )
        self.setAccessibleName(("已点亮。" if self.checked else "未点亮。") + tip)
        self.setToolTip(tip)

    def _set_bulb(self, checked, animate, delta):
        changed = self.checked != checked
        self.checked = checked
        if not animate or reduced_motion():
            self.fade.stop()
            self.effect.stop()
            self.brightness = float(checked)
        elif changed:
            self.effect.stop()
            self.fade.stop()
            start = self.brightness
            self.fade.setStartValue(start)
            self.fade.setEndValue(float(checked))
            self.fade.setDuration(max(100, round(abs(checked - start) * (780 if checked else 530))))
            self.fade.start()
            if checked:
                self._celebrate("orbit" if self.total % 10 == 0 else "sparkle")
        elif delta < 0:
            self.effect.stop()
        self.update()

    def _light(self, value):
        self.brightness = value

    def _celebrate(self, kind):
        if not self.checked or not self.isVisible() or reduced_motion():
            return
        self.effect.stop()
        self.kind = kind
        self.effect.setDuration(1800 if kind == "orbit" else 1250)
        self.effect.start()

    def _draw_bulb(self, p):
        # Local coordinates are in a 160-point ring, with the glass centered at (0,0).
        k = self.brightness

        def blend(cold, warm):
            a, b = QColor(cold), QColor(warm)
            return QColor.fromRgbF(*(x + (y - x) * k for x, y in zip(a.getRgbF(), b.getRgbF())))

        def pen(ink, w):
            return QPen(ink, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

        if k:
            halo = QRadialGradient(0, 0, 26 + 13 * k)
            halo.setColorAt(0, QColor(255, 198, 50, round(190 * k)))
            halo.setColorAt(0.5, QColor(255, 190, 40, round(65 * k * k)))
            halo.setColorAt(1, QColor(255, 178, 25, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(), 39, 39)
        glass = QPainterPath(QPointF(-6.5, 13))
        glass.cubicTo(-6.5, 8, -14.4, 6, -14.4, -3)
        glass.cubicTo(-14.4, -22, 14.4, -22, 14.4, -3)
        glass.cubicTo(14.4, 6, 6.5, 8, 6.5, 13)
        glass.closeSubpath()
        fill = QRadialGradient(-2, -5, 19)
        fill.setColorAt(0, blend(color("#ffffff", "#393a40"), "#fff8bf"))
        fill.setColorAt(0.72, blend(color("#f2f4f7", "#34363d"), "#ffcf4b"))
        fill.setColorAt(1, blend(color("#e1e6ed", "#44464e"), "#ffa727"))
        p.setBrush(fill)
        p.setPen(pen(blend(color("#96a2b1", "#9da6b2"), "#eda024"), 1.9))
        p.drawPath(glass)
        p.setBrush(Qt.BrushStyle.NoBrush)
        wire = QPainterPath(QPointF(-2.4, 12))
        wire.lineTo(-2.4, 4)
        wire.cubicTo(-10, -4, -2, -6, 0, 0)
        wire.cubicTo(2, -6, 10, -4, 2.4, 4)
        wire.lineTo(2.4, 12)
        p.setPen(pen(blend("#9aa6b6", "#db8613"), 1.65))
        p.drawPath(wire)
        p.setPen(pen(blend(color("#8492a3", "#a9b3bf"), color("#9c6731", "#edbc74")), 3))
        for y, w in [(17, 5), (21, 3)]:
            p.drawLine(QPointF(-w, y), QPointF(w, y))
        if k:
            p.setOpacity(k)
            p.setPen(pen(QColor("#f3ae31"), 2.2))
            for angle in [-90, -48, 0, 48, 90]:
                p.save()
                p.rotate(angle)
                p.drawLine(QPointF(0, -21), QPointF(0, -21 - 4 * k))
                p.restore()
            p.setOpacity(1.0)

    def _draw_surprise(self, p):
        if self.effect.state() != QVariantAnimation.State.Running:
            return
        t = self.effect.currentValue()
        p.setPen(Qt.PenStyle.NoPen)
        if self.kind == "heart":
            heart = QPainterPath(QPointF(0, 6))
            heart.cubicTo(-15, -4, -5, -11, 0, -5)
            heart.cubicTo(5, -11, 15, -4, 0, 6)
            p.translate(27 + 4 * sin(t * tau), -14 - 29 * t)
            p.scale(min(1, t * 6), min(1, t * 6))
            p.setOpacity(min(1, (1 - t) * 3))
            p.fillPath(heart, QColor("#f06c64"))
            return
        if self.kind == "orbit":
            for j in range(10):
                u = t - j * 0.009
                if u < 0:
                    continue
                alpha = min(1, t * 6, (1 - t) * 5) * (1 - j / 10)
                p.setOpacity(alpha)
                a = tau * u
                r = 7 - j * 0.45
                p.setBrush(QColor("#ffcc54"))
                p.drawEllipse(QPointF(71 * sin(a), -71 * cos(a)), r, r)
        for i, (x, y) in enumerate([(-32, -25), (30, -40), (36, -14), (-26, -49)]):
            u = (t - 0.21 - i * 0.076) / 0.55
            if 0 < u < 1:
                p.save()
                p.translate(x * (0.75 + 0.35 * u), y - 10 * u)
                p.rotate(32 * u - 16)
                size = sin(u * tau / 2) * (6 if i % 2 else 4)
                p.scale(size, size)
                p.setOpacity(1.0)
                star = QPainterPath(QPointF(0, -1.3))
                for a, b, c, d in [
                    (0.13, -0.12, 1, 0),
                    (0.13, 0.12, 0, 1.3),
                    (-0.13, 0.12, -1, 0),
                    (-0.13, -0.12, 0, -1.3),
                ]:
                    star.quadTo(a, b, c, d)
                p.fillPath(star, QColor("#f8ad27"))
                p.restore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = self.width()
        p.translate(d / 2, d / 2)
        p.setPen(Qt.PenStyle.NoPen)
        radius = d * 0.445
        lit = self.fraction() * 30
        for i in range(30):
            angle = tau * (i + 0.5) / 30
            point = QPointF(radius * sin(angle), -radius * cos(angle))
            amount = max(0.0, min(1.0, lit - i)) * self.fill_opacity()
            size = d * 0.033
            p.setBrush(QColor(color("#e5e7ec", "#4a4b52")))
            p.drawEllipse(point, size, size)
            if amount:
                p.setOpacity(amount)
                p.setBrush(QColor("#e99e43"))
                size *= 1 + 0.38 * sin(amount * tau / 2)
                p.drawEllipse(point, size, size)
                p.setOpacity(1.0)
        p.save()
        p.scale(d / 160, d / 160)
        p.save()
        p.translate(0, -18)
        p.scale(1.1, 1.1)
        if self.isDown():
            p.scale(0.93, 0.93)
        self._draw_bulb(p)
        p.restore()
        self._draw_surprise(p)
        p.restore()
        if self.hasFocus() or self.underMouse():
            p.setPen(QPen(QColor(color("#77d99035", "#909fcdff")), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(), d / 2 - 1.5, d / 2 - 1.5)
        p.end()


class ChargeMeter(QWidget, Meter):
    def __init__(self):
        super().__init__()
        self.init_meter(5)
        self.setFixedHeight(14)
        self.setToolTip("每累计充能 5 次，自动点亮 1 盏灯。进度跨天保留。")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        fraction = self.fraction()
        w = (self.width() - 16) / 5
        gradient = QLinearGradient(0, 0, self.width(), 0)
        gradient.setColorAt(0, QColor("#d97a16"))
        gradient.setColorAt(1, QColor("#ffae46"))
        for i in range(5):
            shape = QRectF(i * (w + 4), 2, w, 10)
            p.setOpacity(1.0)
            p.setBrush(QColor(color("#e5e7ec", "#37c6c6ee")))
            p.drawRoundedRect(shape, 5, 5)
            amount = max(0.0, min(1.0, 5 * fraction - i))
            if amount:
                p.setOpacity(self.fill_opacity())
                shape.setWidth(w * amount)
                p.setBrush(gradient)
                p.drawRoundedRect(shape, 5, 5)
        p.end()


class CheckButton(QPushButton):
    def __init__(self):
        super().__init__()
        self.checked_today = False
        self.animation = transition(self, 320)
        self.setAutoDefault(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFont(system_font(13, QFont.Weight.Medium))

    def display(self, checked, today, animate):
        if checked != self.checked_today:
            self.animation.stop()
            if animate and not reduced_motion():
                self.animation.start()
        self.checked_today = checked
        self.setText(("今日" if today else "当日") + ("已打卡" if checked else "打卡"))
        self.setToolTip("撤销本次打卡" if checked else "为所选日期点亮一盏灯")
        self.setAccessibleName(self.toolTip())
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self.checked_today
        hover = self.underMouse()
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isDown():
            rect.adjust(2, 1, -2, -1)
        if self.hasFocus():
            p.setPen(QPen(QColor("#6ee99e43"), 2))
            p.drawRoundedRect(rect, 17, 17)
            rect.adjust(2, 2, -2, -2)
        p.setPen(Qt.PenStyle.NoPen)
        if active:
            fill = color("#d6edd9" if hover else "#e4f4e6", "#254338")
            ink = color("#186534", "#98e9ac")
        else:
            fill = color("#ffe1bc" if hover else "#ffedd8", "#513a26")
            ink = color("#9c4c00", "#ffce8e")
        p.setBrush(QColor(fill))
        p.drawRoundedRect(rect, 11, 11)
        p.setPen(QColor(ink))
        width = self.fontMetrics().horizontalAdvance(self.text())
        cx = (self.width() - width - 23) / 2 + 8
        p.drawText(QRectF(cx + 15, 0, width + 2, self.height()), Qt.AlignmentFlag.AlignCenter, self.text())
        p.translate(cx, self.height() / 2)
        t = (
            self.animation.currentValue()
            if self.animation.state() == QVariantAnimation.State.Running
            else 1.0
        )
        scale = 1 + 0.17 * sin(t * tau)
        p.scale(scale, scale)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(ink), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QPointF(), 7.2, 7.2)
        if active:
            check = QPainterPath(QPointF(-3.5, 0.1))
            check.lineTo(-1, 2.6)
            check.lineTo(3.5, -2.6)
            p.setClipRect(QRectF(-5, -5, 10 * min(1, 2 * t), 10))
            p.drawPath(check)
        p.end()
