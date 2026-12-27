# -*- coding: utf-8 -*-
"""PetFlow 主窗口：纸感记录、长期待办、努力点灯、专注账本与日历。"""
import ctypes
import math
import random
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set

from PySide6.QtCore import QDate, QEvent, QPoint, QPointF, QRectF, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QTextBlockFormat, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCalendarWidget,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabBar,
    QTableView,
    QTextEdit,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from cosmic_widget import CosmicBadgeWidget, CosmicTrackWidget
from database import APP_DISPLAY_NAME, MICRO_CHECKINS_PER_LAMP, PetFlowDB, format_duration, get_focus_level_info
from lamp_widget import AchievementWidget, LampGridWidget
from numbered_text_edit import NumberedTextEdit, TimestampTextEdit
from styles import EDITOR_LINE_SPACING_PCT, FONT_FAMILY, UI_FONT_NAME
from sync_client import SyncWorker, test_cloud_connection
from text_format import (
    micro_checkin_lines,
    numbered_plan_lines,
    plans_to_text,
    text_to_plans,
    timestamped_progress_lines,
)

WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def set_editor_line_spacing(editor, percentage: int = EDITOR_LINE_SPACING_PCT):
    cursor = QTextCursor(editor.document())
    cursor.select(QTextCursor.SelectionType.Document)
    block_format = QTextBlockFormat()
    block_format.setLineHeight(percentage, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
    cursor.setBlockFormat(block_format)


class RecordCalendarWidget(QCalendarWidget):
    """自定义紧凑日历：当日有记录自动标记（浅红底 + 红点）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.recorded_dates: Set[str] = set()
        self.focus_minutes_map = {}
        self.setGridVisible(False)
        self.setNavigationBarVisible(False)
        self.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.SingleLetterDayNames)
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setMinimumHeight(184)
        self.setMaximumHeight(214)
        for weekday in Qt.DayOfWeek:
            header_format = QTextCharFormat()
            color = "#94A3B8" if weekday in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday) else "#64748B"
            header_format.setForeground(QColor(color))
            self.setWeekdayTextFormat(weekday, header_format)
        calendar_view = self.findChild(QTableView)
        if calendar_view is not None:
            calendar_view.viewport().setMouseTracking(True)

    def set_recorded_dates(self, dates: List[str]):
        self.recorded_dates = set(dates)
        self.updateCells()

    def set_focus_minutes_map(self, focus_map):
        self.focus_minutes_map = dict(focus_map)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            calendar_view = self.findChild(QTableView)
            if calendar_view is not None:
                position = calendar_view.viewport().mapFromGlobal(event.globalPos())
                index = calendar_view.indexAt(position)
                if index.isValid():
                    first_day = QDate(self.yearShown(), self.monthShown(), 1)
                    offset = first_day.dayOfWeek() - 1
                    cell_date = first_day.addDays(index.row() * 7 + index.column() - offset)
                    key = cell_date.toString("yyyy-MM-dd")
                    minutes = self.focus_minutes_map.get(key, 0)
                    level = get_focus_level_info(minutes)
                    message = f"{key}\n专注 {format_duration(minutes)} · {level['icon']} {level['name']}"
                    QToolTip.showText(event.globalPos(), message, calendar_view.viewport())
                    return True
        return super().event(event)

    def paintCell(self, painter: QPainter, rect, qdate: QDate):
        date_key = qdate.toString("yyyy-MM-dd")
        is_selected = qdate == self.selectedDate()
        has_record = date_key in self.recorded_dates
        is_current_month = qdate.month() == self.monthShown()

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        box = QRectF(rect.adjusted(3, 1, -3, -1))
        if is_selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#0F172A"))
            painter.drawRoundedRect(box, 7, 7)
            text_color = QColor("#FFFFFF")
        elif has_record and is_current_month:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FFF1F2"))
            painter.drawRoundedRect(box, 7, 7)
            text_color = QColor("#BE123C")
        else:
            text_color = QColor("#334155") if is_current_month else QColor("#CBD5E1")

        font = QFont(UI_FONT_NAME, 9)
        font.setWeight(QFont.Weight.DemiBold if (is_selected or has_record) else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(text_color)
        text_rect = rect.adjusted(0, -2, 0, -4) if has_record else rect.adjusted(0, -1, 0, -1)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, str(qdate.day()))

        if has_record:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#FDA4AF") if is_selected else QColor("#E11D48"))
            cx = rect.center().x()
            cy = rect.bottom() - 4.5
            painter.drawEllipse(QPointF(cx, cy), 1.6, 1.6)

        painter.restore()


class HabitSwitchDialog(QDialog):
    """Default to rename. Only an explicit and confirmed switch changes dates."""

    def __init__(self, db: PetFlowDB, parent=None):
        super().__init__(parent)
        self.db = db
        self.habit = db.get_active_habit()
        self.archives = db.list_habit_archives()
        self.setWindowTitle("管理习惯")
        self.setFixedWidth(430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        self.mode = QTabBar()
        self.mode.setDrawBase(False)
        self.mode.setExpanding(True)
        self.mode.setAccessibleName("操作")
        self.mode.addTab("修改名称")
        self.mode.addTab("更换习惯")
        if self.archives:
            self.mode.addTab("恢复历史习惯")
        layout.addWidget(self.mode)
        self.hint = QLabel()
        self.hint.setObjectName("MutedHint")
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.hint)
        self.input_habit = QLineEdit(self.habit["habit_name"])
        self.input_habit.setAccessibleName("习惯名称")
        self.input_new = QLineEdit()
        self.input_new.setPlaceholderText("输入新的习惯名称")
        self.input_new.setAccessibleName("新习惯名称")
        self.history = QComboBox()
        self.history.setAccessibleName("本机归档")
        self.history.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for item in self.archives:
            stamp = datetime.fromisoformat(item["archived_at"].replace("Z", "+00:00")).astimezone()
            self.history.addItem(
                f"{item['habit_name']}  ·  {len(item['checked_dates'])} 天  ·  {stamp:%Y-%m-%d %H:%M}",
                item["id"],
            )
        self.fields = [self.input_habit, self.input_new, self.history]
        for field in self.fields:
            layout.addWidget(field)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("取消")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.save = QPushButton()
        self.save.setObjectName("PrimaryBtn")
        self.save.setDefault(True)
        self.save.clicked.connect(self._on_save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save)
        layout.addLayout(buttons)
        self.mode.currentChanged.connect(self._change_mode)
        self.input_habit.textChanged.connect(self._validate)
        self.input_new.textChanged.connect(self._validate)
        self._change_mode(0)

    def _validate(self):
        mode = self.mode.currentIndex()
        if mode == 2:
            self.save.setEnabled(self.history.currentData() is not None)
        else:
            name = self.fields[mode].text().strip()
            self.save.setEnabled(bool(name and name != self.habit["habit_name"]))

    def _change_mode(self, mode):
        for number, field in enumerate(self.fields):
            field.setVisible(number == mode)
        self.hint.setText([
            f"只修改名称，保留已打卡的 {self.habit['check_in_count']} 天、充能和所有成就。",
            "新习惯从 0 天开始。原打卡归档到本机，保留充能和永久太阳。",
            "选择本机归档，恢复当时的名称和打卡日期。当前习惯会先归档。",
        ][mode])
        self.save.setText(["保存名称", "更换习惯…", "恢复习惯…"][mode])
        self.fields[mode].setFocus()
        if mode < 2:
            self.fields[mode].selectAll()
        self._validate()

    def _confirm(self, title, message):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("管理习惯")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(title + "？")
        dialog.setInformativeText(message)
        confirm = dialog.addButton(title, QMessageBox.ButtonRole.AcceptRole)
        cancel = dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == confirm

    def _on_save(self):
        mode = self.mode.currentIndex()
        version = self.habit["updated_at"]
        try:
            if mode == 0:
                self.db.rename_habit(self.input_habit.text(), expected_version=version)
            else:
                restore = mode == 2
                if restore:
                    item = self.archives[self.history.currentIndex()]
                    target = item["habit_name"]
                    days = len(item["checked_dates"])
                else:
                    target, days = self.input_new.text().strip(), 0
                current = self.db.get_active_habit()
                if not self._confirm(
                    "恢复习惯" if restore else "更换习惯",
                    f"「{current['habit_name']}」的 {current['check_in_count']} 天打卡会归档在这台电脑。"
                    f"切换到「{target}」后，主打卡为 {days} 天。"
                    "启用云同步时，其他设备也将切换。充能、永久太阳和日记不变。",
                ):
                    return
                if restore:
                    self.db.switch_habit(archive_id=self.history.currentData(), expected_version=version)
                else:
                    self.db.switch_habit(target, expected_version=version)
        except (ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "未保存习惯", str(exc))
            return
        self.accept()


class FocusEntryDialog(QDialog):
    def __init__(self, current_minutes: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("自定义专注时长")
        self.setFixedWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["追加专注时长", "覆盖当日总时长"])
        layout.addWidget(self.mode_combo)
        self.input_minutes = QLineEdit("25")
        self.input_minutes.setPlaceholderText("输入分钟数")
        self.input_minutes.returnPressed.connect(self._accept_minutes)
        layout.addWidget(self.input_minutes)
        current = QLabel(f"当前合计：{format_duration(current_minutes)}")
        layout.addWidget(current)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("确定")
        save.setObjectName("PrimaryBtn")
        save.clicked.connect(self._accept_minutes)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        self.input_minutes.setFocus()
        self.input_minutes.selectAll()

    def _accept_minutes(self):
        try:
            minutes = int(self.input_minutes.text().strip())
        except ValueError:
            QMessageBox.warning(self, "提示", "请输入有效的整数分钟数。")
            return
        is_add = self.mode_combo.currentIndex() == 0
        if (is_add and minutes <= 0) or (not is_add and minutes < 0):
            QMessageBox.warning(self, "提示", "追加时长需大于 0，覆盖总时长不能小于 0。")
            return
        self.accept()

    def values(self):
        return self.mode_combo.currentIndex() == 0, int(self.input_minutes.text().strip())


class ChargeBurstOverlay(QWidget):
    """点击充能或点亮灯时的轻量金色粒子迸发 + 光环 + 飘字特效层（透明可穿透）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._bursts: List[Dict] = []
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def trigger(self, origin: QPointF, label: str = "+1 ⚡", milestone: bool = False):
        if self.parentWidget() is not None:
            self.setGeometry(self.parentWidget().rect())
        count = 24 if milestone else 14
        palette = (
            [QColor("#F59E0B"), QColor("#FBBF24"), QColor("#FDE68A"), QColor("#FB923C"), QColor("#34D399")]
            if milestone
            else [QColor("#F59E0B"), QColor("#FBBF24"), QColor("#FCD34D"), QColor("#FB923C")]
        )
        particles = []
        for idx in range(count):
            base_angle = (math.tau * idx / count) + random.uniform(-0.18, 0.18)
            speed = random.uniform(52.0, 118.0) if milestone else random.uniform(34.0, 80.0)
            particles.append({
                "vx": math.cos(base_angle) * speed,
                "vy": math.sin(base_angle) * speed - (22.0 if milestone else 14.0),
                "size": random.uniform(2.8, 5.4) if milestone else random.uniform(2.2, 4.2),
                "color": random.choice(palette),
                "diamond": idx % 3 == 0,
            })
        self._bursts.append({
            "origin": QPointF(origin),
            "label": label,
            "milestone": milestone,
            "start": time.monotonic(),
            "duration": 0.92 if milestone else 0.68,
            "particles": particles,
        })
        self.raise_()
        self.show()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _tick(self):
        now = time.monotonic()
        self._bursts = [b for b in self._bursts if now - b["start"] < b["duration"]]
        if not self._bursts:
            self._timer.stop()
            self.hide()
            return
        self.update()

    def paintEvent(self, event):
        if not self._bursts:
            return
        now = time.monotonic()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for burst in self._bursts:
            t = max(0.0, min(1.0, (now - burst["start"]) / burst["duration"]))
            ease_out = 1.0 - (1.0 - t) ** 3
            fade = max(0.0, 1.0 - (t ** 1.65))
            ox, oy = burst["origin"].x(), burst["origin"].y()

            # 1. Expanding golden energy ripple ring(s)
            ring_r = 10.0 + ease_out * (62.0 if burst["milestone"] else 40.0)
            ring_color = QColor("#F59E0B")
            ring_color.setAlphaF(fade * 0.58)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ring_color, 2.6 * (1.0 - t * 0.5)))
            painter.drawEllipse(QPointF(ox, oy), ring_r, ring_r)

            if burst["milestone"] and t > 0.12:
                t2 = min(1.0, (t - 0.12) / 0.88)
                ring_r2 = 8.0 + (1.0 - (1.0 - t2) ** 3) * 44.0
                c2 = QColor("#FBBF24")
                c2.setAlphaF(max(0.0, 1.0 - t2 ** 1.5) * 0.48)
                painter.setPen(QPen(c2, 2.0))
                painter.drawEllipse(QPointF(ox, oy), ring_r2, ring_r2)

            # 2. Golden sparks
            painter.setPen(Qt.PenStyle.NoPen)
            for p in burst["particles"]:
                px = ox + p["vx"] * ease_out
                py = oy + p["vy"] * ease_out + 24.0 * (t * t)
                c = QColor(p["color"])
                c.setAlphaF(fade * 0.92)
                painter.setBrush(c)
                sz = p["size"] * (1.0 - t * 0.45)
                if p["diamond"]:
                    painter.save()
                    painter.translate(px, py)
                    painter.rotate(45.0)
                    painter.drawRoundedRect(QRectF(-sz, -sz, sz * 2, sz * 2), 1.0, 1.0)
                    painter.restore()
                else:
                    painter.drawEllipse(QPointF(px, py), sz, sz)

            # 3. Floating pill text
            if burst["label"]:
                lift = 14.0 + ease_out * (42.0 if burst["milestone"] else 30.0)
                text_alpha = max(0.0, 1.0 - max(0.0, (t - 0.25) / 0.75) ** 1.4)
                font = QFont()
                font.setPointSize(11 if burst["milestone"] else 10)
                font.setBold(True)
                painter.setFont(font)
                fm = painter.fontMetrics()
                tw = fm.horizontalAdvance(burst["label"])
                th = fm.height()
                pill_rect = QRectF(ox - tw / 2.0 - 10.0, oy - lift - th / 2.0 - 3.0, tw + 20.0, th + 6.0)
                bg = QColor("#FFFBEB" if burst["milestone"] else "#FFFFFF")
                bg.setAlphaF(text_alpha * 0.94)
                border = QColor("#F59E0B")
                border.setAlphaF(text_alpha * 0.7)
                painter.setBrush(bg)
                painter.setPen(QPen(border, 1.2))
                painter.drawRoundedRect(pill_rect, pill_rect.height() / 2.0, pill_rect.height() / 2.0)
                tc = QColor("#B45309")
                tc.setAlphaF(text_alpha)
                painter.setPen(tc)
                painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, burst["label"])


class MicroProgressDots(QWidget):
    """5 格充能能量点（跨天满 5 次额外点亮 1 盏灯）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filled = 0
        self.setFixedSize(62, 16)

    def set_filled(self, count: int):
        self._filled = max(0, min(MICRO_CHECKINS_PER_LAMP, int(count)))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cy = self.height() / 2.0
        for idx in range(MICRO_CHECKINS_PER_LAMP):
            cx = 7.0 + idx * 12.0
            lit = idx < self._filled
            painter.setPen(Qt.PenStyle.NoPen)
            if lit:
                glow = QColor("#F59E0B")
                glow.setAlpha(45)
                painter.setBrush(glow)
                painter.drawEllipse(QPointF(cx, cy), 5.6, 5.6)
            painter.setBrush(QColor("#F59E0B" if lit else "#E2E8F0"))
            painter.drawEllipse(QPointF(cx, cy), 3.6, 3.6)


class MicroCheckinListDialog(QDialog):
    """查看与管理当日充能记录明细。"""

    def __init__(self, db: PetFlowDB, date_key: str, parent=None):
        super().__init__(parent)
        self.db = db
        self.date_key = date_key
        self.changed = False
        self.setWindowTitle(f"{date_key} 充能明细")
        self.setFixedSize(400, 360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.lbl_summary = QLabel()
        self.lbl_summary.setObjectName("MutedHint")
        layout.addWidget(self.lbl_summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget()
        self.host.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.host)
        self.list_layout.setContentsMargins(0, 0, 2, 0)
        self.list_layout.setSpacing(4)
        scroll.setWidget(self.host)
        layout.addWidget(scroll, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_close = QPushButton("关闭")
        btn_close.setObjectName("PrimaryBtn")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_close)
        layout.addLayout(btns)
        self._refresh()

    def _refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        stats = self.db.get_lamp_stats(self.date_key)
        items = stats["date_micro_items"]
        self.lbl_summary.setText(
            f"当日 {len(items)} 次 · 累计 {stats['total_micro']} 次（额外点亮 {stats['bonus_lamps']} 盏，距下盏 {stats['micro_remainder']}/{MICRO_CHECKINS_PER_LAMP}）"
        )
        if not items:
            empty = QLabel("当天还没有充能记录。")
            empty.setObjectName("MutedHint")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(0, 40, 0, 0)
            self.list_layout.addWidget(empty)
        for entry in reversed(items):
            row = QFrame()
            row.setObjectName("CleanCard")
            r_lay = QHBoxLayout(row)
            r_lay.setContentsMargins(10, 7, 8, 7)
            r_lay.setSpacing(8)
            lbl_t = QLabel(entry["time_str"] or "--:--")
            if sys.platform == "darwin":
                from mac_style import system_font
                lbl_t.setObjectName("MutedHint")
                lbl_t.setFont(system_font(12, tabular=True))
            else:
                lbl_t.setStyleSheet("font-size: 12px; color: #94A3B8; font-weight: 600;")
            lbl_note = QLabel(entry["note"] or "完成一次充能 ⚡")
            lbl_note.setWordWrap(True)
            lbl_note.setStyleSheet("font-size: 14px;")
            btn_del = QPushButton("删除")
            btn_del.setObjectName("GhostLink")
            btn_del.clicked.connect(lambda _=False, cid=entry["client_id"]: self._delete(cid))
            r_lay.addWidget(lbl_t)
            r_lay.addWidget(lbl_note, 1)
            r_lay.addWidget(btn_del)
            self.list_layout.addWidget(row)
        self.list_layout.addStretch()

    def _delete(self, client_id: str):
        if self.db.delete_micro_checkin(client_id):
            self.changed = True
            self._refresh()


class CloudSyncDialog(QDialog):
    """Cloudflare Workers 云同步配置与手动同步对话框。"""

    def __init__(self, settings: QSettings, on_sync_now, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._on_sync_now = on_sync_now
        self.setWindowTitle("Cloudflare 云同步设置")
        self.setFixedWidth(482)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        desc = QLabel("填写部署好的 Cloudflare Worker 地址与访问口令即可在手机网页与电脑端自动双向同步。")
        desc.setObjectName("MutedHint")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addWidget(QLabel("云端服务地址（Worker URL）"))
        self.input_url = QLineEdit(str(self.settings.value("sync/url", "")))
        self.input_url.setPlaceholderText("例如 https://sync.example.com")
        layout.addWidget(self.input_url)

        layout.addWidget(QLabel("专属访问口令（SYNC_TOKEN）"))
        token_row = QHBoxLayout()
        self.input_token = QLineEdit(str(self.settings.value("sync/token", "")))
        self.input_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_token.setPlaceholderText("与 Cloudflare Worker Secret 一致")
        btn_eye = QPushButton("显示")
        btn_eye.setObjectName("CompactBtn")
        btn_eye.setCheckable(True)
        btn_eye.toggled.connect(
            lambda checked: (
                self.input_token.setEchoMode(
                    QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
                ),
                btn_eye.setText("隐藏" if checked else "显示"),
            )
        )
        token_row.addWidget(self.input_token, 1)
        token_row.addWidget(btn_eye)
        layout.addLayout(token_row)

        self.chk_auto = QCheckBox("开启后台自动同步（启动、切回窗口、编辑后与每 30 秒）")
        self.chk_auto.setChecked(self.settings.value("sync/auto", True, type=bool))
        layout.addWidget(self.chk_auto)

        last_sync = str(self.settings.value("sync/last_sync_display", "尚未同步"))
        self.lbl_info = QLabel(f"上次同步：{last_sync}")
        self.lbl_info.setObjectName("MutedHint")
        self.lbl_info.setWordWrap(True)
        layout.addWidget(self.lbl_info)

        action_row = QHBoxLayout()
        btn_test = QPushButton("测试连接")
        btn_test.clicked.connect(self._test_conn)
        btn_copy_url = QPushButton("复制手机网址")
        btn_copy_url.clicked.connect(self._copy_mobile_url)
        action_row.addWidget(btn_test)
        action_row.addWidget(btn_copy_url)
        action_row.addStretch()
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存并同步")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self._save_and_sync)
        action_row.addWidget(btn_cancel)
        action_row.addWidget(btn_save)
        layout.addLayout(action_row)

    def _test_conn(self):
        url = self.input_url.text().strip()
        token = self.input_token.text().strip()
        try:
            res = test_cloud_connection(url, token)
            habit_name = (res.get("habit") or {}).get("habit_name", "")
            self.lbl_info.setText(f"连接成功！云端习惯：{habit_name or '已就绪'}")
        except Exception as exc:
            self.lbl_info.setText(f"连接失败：{exc}")

    def _copy_mobile_url(self):
        url = self.input_url.text().strip()
        if not url:
            QMessageBox.information(self, "提示", "请先填写云端服务地址。")
            return
        QApplication.clipboard().setText(url)
        self.lbl_info.setText("已复制手机网页地址，可在手机浏览器打开并添加到主屏幕。")

    def _save_and_sync(self):
        self.settings.setValue("sync/url", self.input_url.text().strip().rstrip("/"))
        self.settings.setValue("sync/token", self.input_token.text().strip())
        self.settings.setValue("sync/auto", self.chk_auto.isChecked())
        self.settings.sync()
        self.accept()
        if self.input_url.text().strip():
            self._on_sync_now(manual=True)


class BacklogRow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.delete_button = None

    def set_delete_button(self, button):
        self.delete_button = button

    def enterEvent(self, event):
        if self.delete_button is not None:
            self.delete_button.setText("×")
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.delete_button is not None:
            self.delete_button.setText("")
        super().leaveEvent(event)


class MainWindow(QWidget):
    hide_to_tray_requested = Signal()

    def __init__(self, db: PetFlowDB):
        super().__init__()
        self.db = db
        self.today_key = date.today().isoformat()
        self.selected_date = self.today_key
        self._loading_ui = False
        self.focus_period = "day"
        self.last_focus_change = None
        self._show_completed_backlog = False
        self._last_completed_backlog_id = None
        self._focused_pane = None
        self._pre_focus_states = None
        self._sync_worker = None
        self._sync_pending_after_current = False
        self.settings = QSettings("PetFlow", "MainWindow")

        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.setInterval(350)
        self.autosave_timer.timeout.connect(self._save_text_fields)

        self.sync_debounce_timer = QTimer(self)
        self.sync_debounce_timer.setSingleShot(True)
        self.sync_debounce_timer.setInterval(2500)
        self.sync_debounce_timer.timeout.connect(lambda: self._trigger_cloud_sync(manual=False))

        self.sync_poll_timer = QTimer(self)
        self.sync_poll_timer.setInterval(30000)
        self.sync_poll_timer.timeout.connect(lambda: self._trigger_cloud_sync(manual=False))

        self.status_reset_timer = QTimer(self)
        self.status_reset_timer.setSingleShot(True)
        self.status_reset_timer.setInterval(4000)
        self.status_reset_timer.timeout.connect(lambda: self.lbl_status_hint.setText("已自动保存"))

        self.setObjectName("RootContainer")
        self.setWindowTitle(f"{APP_DISPLAY_NAME} 努力点灯 — 习惯养成与每日工作记录")
        self.resize(1440, 860)
        self.setMinimumSize(1280, 760)

        self._build_ui()
        self.fx_overlay = ChargeBurstOverlay(self)
        self._restore_view_state()
        self.load_date_view(self.today_key)
        self.day_timer = QTimer(self)
        self.day_timer.timeout.connect(self._refresh_today)
        self.day_timer.start(1000)
        self._refresh_sync_button_state()
        if self._is_auto_sync_ready():
            self.sync_poll_timer.start()
            QTimer.singleShot(1200, lambda: self._trigger_cloud_sync(manual=False))

    # ---------- UI Construction ----------
    @staticmethod
    def _apply_soft_shadow(card: QFrame):
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(14)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(15, 23, 42, 13))
        card.setGraphicsEffect(shadow)

    def _apply_windows_titlebar_style(self):
        if sys.platform != "win32" or getattr(self, "_dwm_applied", False):
            return
        try:
            hwnd = int(self.winId())
            if not hwnd:
                return
            dwmapi = ctypes.windll.dwmapi
            caption_color = ctypes.c_int(0x00F8F5F3)  # #F3F5F8 -> 0x00BBGGRR
            text_color = ctypes.c_int(0x002A170F)     # #0F172A -> 0x00BBGGRR
            dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
            dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
            self._dwm_applied = True
        except Exception:
            pass

    def _refresh_today(self):
        today = date.today().isoformat()
        if today == self.today_key or self._loading_ui or QApplication.activeModalWidget():
            return
        follow_today = self.selected_date == self.today_key
        if self.autosave_timer.isActive():
            self._save_text_fields()
        self.today_key = today
        self.load_date_view(today if follow_today else self.selected_date)
        self._schedule_cloud_sync()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (event.type() == QEvent.Type.ActivationChange and self.isActiveWindow()
                and hasattr(self, "day_timer")):
            self._refresh_today()
            if self._is_auto_sync_ready() and self._sync_worker is None:
                self._schedule_cloud_sync()

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_windows_titlebar_style()
        if hasattr(self, "fx_overlay"):
            self.fx_overlay.setGeometry(self.rect())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "fx_overlay"):
            self.fx_overlay.setGeometry(self.rect())

    def _spawn_charge_effect(self, widget: QWidget, label: str = "+1 ⚡", milestone: bool = False):
        if not hasattr(self, "fx_overlay") or widget is None or not self.isVisible():
            return
        center = widget.mapTo(self, QPoint(widget.width() // 2, widget.height() // 2))
        self.fx_overlay.trigger(QPointF(center), label=label, milestone=milestone)

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(14)

        root.addWidget(self._build_sidebar(), 0)
        root.addWidget(self._build_workspace(), 1)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setMinimumWidth(296)
        sidebar.setMaximumWidth(306)
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        lay.addWidget(self._build_calendar_card(), 0)
        lay.addWidget(self._build_focus_card(), 0)
        lay.addWidget(self._build_lamp_card(), 1)
        return sidebar

    def _build_calendar_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("CleanCard")
        self._apply_soft_shadow(card)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 10, 12, 8)
        c_lay.setSpacing(4)

        c_head = QHBoxLayout()
        previous = QPushButton("‹")
        previous.setObjectName("NavIconBtn")
        previous.setFixedSize(28, 26)
        previous.setToolTip("上一个月")
        self.lbl_month_title = QLabel()
        self.lbl_month_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_month_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F172A;")
        following = QPushButton("›")
        following.setObjectName("NavIconBtn")
        following.setFixedSize(28, 26)
        following.setToolTip("下一个月")
        btn_today = QPushButton("今")
        btn_today.setObjectName("CompactBtn")
        btn_today.setFixedSize(30, 26)
        btn_today.setToolTip("跳转至今天")
        btn_today.clicked.connect(self._go_to_today)
        c_head.addWidget(previous)
        c_head.addWidget(self.lbl_month_title, 1)
        c_head.addWidget(following)
        c_head.addWidget(btn_today)
        c_lay.addLayout(c_head)

        self.calendar = RecordCalendarWidget(self)
        self.calendar.clicked.connect(self._on_calendar_clicked)
        self.calendar.currentPageChanged.connect(self._update_calendar_month_title)
        previous.clicked.connect(self.calendar.showPreviousMonth)
        following.clicked.connect(self.calendar.showNextMonth)
        self._update_calendar_month_title(self.calendar.yearShown(), self.calendar.monthShown())
        c_lay.addWidget(self.calendar)
        return card

    def _build_focus_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("CleanCard")
        self._apply_soft_shadow(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(3)
        title = QLabel("专注统计")
        title.setObjectName("CardTitle")
        header.addWidget(title)
        header.addStretch()
        self.focus_period_buttons = {}
        for period, label in (("day", "当日"), ("week", "本周"), ("total", "累计")):
            button = QPushButton(label)
            button.setObjectName("FocusPeriodBtn")
            button.setFixedHeight(25)
            button.clicked.connect(lambda _=False, p=period: self._set_focus_period(p))
            self.focus_period_buttons[period] = button
            header.addWidget(button)
        layout.addLayout(header)

        level_row = QHBoxLayout()
        level_row.setSpacing(7)
        self.focus_badge = CosmicBadgeWidget(24, self)
        self.lbl_focus_level = QLabel("未启程 · Lv.0")
        self.lbl_focus_level.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        self.lbl_focus_summary = QLabel("当日 0m")
        self.lbl_focus_summary.setStyleSheet("font-size: 13px; font-weight: 600; color: #475569;")
        level_row.addWidget(self.focus_badge)
        level_row.addWidget(self.lbl_focus_level, 1)
        level_row.addWidget(self.lbl_focus_summary)
        layout.addLayout(level_row)

        next_row = QHBoxLayout()
        next_row.setSpacing(5)
        self.lbl_focus_next = QLabel("再专注 1m →")
        self.lbl_focus_next.setStyleSheet("font-size: 13px; color: #64748B;")
        self.focus_next_badge = CosmicBadgeWidget(18, self)
        self.lbl_focus_next_name = QLabel("陨石")
        self.lbl_focus_next_name.setStyleSheet("font-size: 13px; color: #475569; font-weight: 600;")
        self.btn_focus_undo = QPushButton("撤销")
        self.btn_focus_undo.setObjectName("UndoLinkBtn")
        self.btn_focus_undo.setEnabled(False)
        self.btn_focus_undo.clicked.connect(self._undo_focus_change)
        next_row.addWidget(self.lbl_focus_next)
        next_row.addWidget(self.focus_next_badge)
        next_row.addWidget(self.lbl_focus_next_name)
        next_row.addStretch()
        next_row.addWidget(self.btn_focus_undo)
        layout.addLayout(next_row)

        self.focus_progress = QProgressBar()
        self.focus_progress.setObjectName("FocusProgressBar")
        self.focus_progress.setRange(0, 100)
        self.focus_progress.setTextVisible(False)
        self.focus_progress.setFixedHeight(6)
        layout.addWidget(self.focus_progress)

        self.focus_track = CosmicTrackWidget(self)
        layout.addWidget(self.focus_track)

        quick = QHBoxLayout()
        quick.setSpacing(5)
        for label, minutes in (("+25m", 25), ("+50m", 50), ("+1h", 60), ("−25m", -25)):
            button = QPushButton(label)
            button.setObjectName("FocusQuickBtn")
            button.clicked.connect(lambda _=False, delta=minutes: self._adjust_focus_minutes(delta))
            quick.addWidget(button)
        custom = QPushButton("自定义")
        custom.setObjectName("FocusQuickBtn")
        custom.clicked.connect(self._open_focus_entry_dialog)
        quick.addWidget(custom)
        layout.addLayout(quick)
        return card

    def _build_lamp_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("CleanCard")
        self._apply_soft_shadow(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(5)

        top_row = QHBoxLayout()
        self.lbl_habit_title = QLabel()
        self.lbl_habit_title.setObjectName("CardTitle")
        self.lbl_habit_title.setWordWrap(False)
        self.lbl_stage_badge = QLabel("第 1 轮")
        self.lbl_stage_badge.setStyleSheet(
            "background-color: #FEF3C7; color: #92400E; border-radius: 6px; padding: 2px 7px; font-size: 12px; font-weight: 700;"
        )
        btn_change = QPushButton("管理习惯")
        btn_change.setObjectName("GhostLink")
        btn_change.clicked.connect(self._open_habit_dialog)
        top_row.addWidget(self.lbl_habit_title, 1)
        top_row.addWidget(self.lbl_stage_badge)
        top_row.addWidget(btn_change)
        lay.addLayout(top_row)

        self.achievement_bar = AchievementWidget(self)
        lay.addWidget(self.achievement_bar)

        self.lamp_grid = LampGridWidget(self)
        self.lamp_grid.clicked.connect(self._on_lamp_clicked)
        lay.addWidget(self.lamp_grid, 1)

        self.btn_checkin = QPushButton("点亮今日一盏灯")
        self.btn_checkin.setObjectName("LampActionBtn")
        self.btn_checkin.clicked.connect(self.toggle_checkin_for_selected_date)
        lay.addWidget(self.btn_checkin)

        micro_div = QFrame()
        micro_div.setObjectName("HDivider")
        lay.addWidget(micro_div)

        micro_head = QHBoxLayout()
        micro_head.setSpacing(4)
        self.lbl_micro_title = QLabel("⚡ 充能 · 0 次")
        self.lbl_micro_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #334155;")
        self.micro_dots = MicroProgressDots(self)
        self.lbl_micro_progress = QLabel("0/5")
        self.lbl_micro_progress.setStyleSheet("font-size: 11px; color: #94A3B8; font-weight: 600;")
        self.btn_micro_list = QPushButton("明细")
        self.btn_micro_list.setObjectName("GhostLink")
        self.btn_micro_list.setStyleSheet("padding: 1px 4px; font-size: 11px;")
        self.btn_micro_list.clicked.connect(self._open_micro_list_dialog)
        self.btn_micro_undo = QPushButton("撤销")
        self.btn_micro_undo.setObjectName("GhostLink")
        self.btn_micro_undo.setStyleSheet("padding: 1px 4px; font-size: 11px;")
        self.btn_micro_undo.clicked.connect(self._undo_micro_checkin)
        micro_head.addWidget(self.lbl_micro_title)
        micro_head.addWidget(self.micro_dots)
        micro_head.addWidget(self.lbl_micro_progress)
        micro_head.addStretch()
        micro_head.addWidget(self.btn_micro_list)
        micro_head.addWidget(self.btn_micro_undo)
        lay.addLayout(micro_head)

        micro_input_row = QHBoxLayout()
        micro_input_row.setSpacing(7)
        self.input_micro_note = QLineEdit()
        self.input_micro_note.setObjectName("MicroNoteInput")
        self.input_micro_note.setFixedHeight(32)
        self.input_micro_note.setPlaceholderText("备注(可选)")
        self.input_micro_note.returnPressed.connect(self._add_micro_checkin)
        self.btn_micro_plus = QPushButton("充能 +1")
        self.btn_micro_plus.setObjectName("MicroPlusBtn")
        self.btn_micro_plus.setFixedHeight(34)
        self.btn_micro_plus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_micro_plus.setToolTip("充能 +1（跨天每满 5 次额外点亮 1 盏灯，不设上限）")
        self.btn_micro_plus.clicked.connect(self._add_micro_checkin)
        micro_input_row.addWidget(self.input_micro_note, 2)
        micro_input_row.addWidget(self.btn_micro_plus, 3)
        lay.addLayout(micro_input_row)
        return card

    def _build_workspace(self) -> QWidget:
        ws = QWidget()
        lay = QVBoxLayout(ws)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(2, 0, 2, 0)
        top_bar.setSpacing(8)

        previous = QPushButton("‹")
        previous.setObjectName("NavIconBtn")
        previous.setFixedSize(28, 28)
        previous.setToolTip("前一天")
        previous.clicked.connect(lambda: self._change_selected_date(-1))
        following = QPushButton("›")
        following.setObjectName("NavIconBtn")
        following.setFixedSize(28, 28)
        following.setToolTip("后一天")
        following.clicked.connect(lambda: self._change_selected_date(1))
        self.lbl_date_title = QLabel()
        self.lbl_date_title.setStyleSheet(
            f"font-family: {FONT_FAMILY}; font-size: 20px; font-weight: 700; color: #0F172A;"
        )
        self.lbl_date_badge = QLabel("今天")

        self.lbl_status_hint = QLabel("已自动保存")
        self.lbl_status_hint.setObjectName("MutedHint")
        self.btn_undo_backlog = QPushButton("撤回待办完成")
        self.btn_undo_backlog.setObjectName("UndoLinkBtn")
        self.btn_undo_backlog.setVisible(False)
        self.btn_undo_backlog.clicked.connect(self._undo_backlog_done)

        self.btn_cloud_sync = QPushButton("云同步")
        self.btn_cloud_sync.setToolTip("配置 Cloudflare 手机同步与手动同步")
        self.btn_cloud_sync.clicked.connect(self._open_cloud_sync_dialog)

        btn_copy_day = QPushButton("复制当日")
        btn_copy_day.clicked.connect(self._copy_current_day)
        btn_export_txt = QPushButton("导出全部 TXT")
        btn_export_txt.setObjectName("PrimaryInkBtn")
        btn_export_txt.setToolTip("将所有日期的全部记录一键导出为 TXT 文本，方便用 AI 复盘")
        btn_export_txt.clicked.connect(self._export_all_txt)

        top_bar.addWidget(previous)
        top_bar.addWidget(self.lbl_date_title)
        top_bar.addWidget(following)
        top_bar.addWidget(self.lbl_date_badge)
        top_bar.addSpacing(4)
        top_bar.addWidget(self.lbl_status_hint, 1)
        top_bar.addWidget(self.btn_undo_backlog)
        top_bar.addWidget(self.btn_cloud_sync)
        top_bar.addWidget(btn_copy_day)
        top_bar.addWidget(btn_export_txt)
        lay.addLayout(top_bar)

        self.history_banner = QFrame()
        self.history_banner.setObjectName("HistoryBanner")
        history_layout = QHBoxLayout(self.history_banner)
        history_layout.setContentsMargins(12, 6, 10, 6)
        self.history_banner_text = QLabel()
        self.history_banner_text.setStyleSheet("font-size: 14px; color: #92400E; background: transparent; border: none;")
        self.btn_back_today = QPushButton("返回今天")
        self.btn_back_today.setObjectName("UndoLinkBtn")
        self.btn_back_today.clicked.connect(self._go_to_today)
        history_layout.addWidget(self.history_banner_text, 1)
        history_layout.addWidget(self.btn_back_today)
        lay.addWidget(self.history_banner)
        self.history_banner.setVisible(False)

        # Main vertical splitter: Upper planning row (~35%) + Lower deep writing row (~65%)
        v_splitter = QSplitter(Qt.Orientation.Vertical)
        v_splitter.setChildrenCollapsible(False)
        v_splitter.setHandleWidth(8)

        # Upper Band: Work Plan | Life Plan | Backlog
        upper_card = QFrame()
        upper_card.setObjectName("CleanCard")
        self._apply_soft_shadow(upper_card)
        upper_card.setMinimumHeight(175)
        u_lay = QHBoxLayout(upper_card)
        u_lay.setContentsMargins(0, 0, 0, 0)
        u_lay.setSpacing(0)

        upper_split = QSplitter(Qt.Orientation.Horizontal)
        upper_split.setChildrenCollapsible(False)
        upper_split.setHandleWidth(1)
        upper_split.setStyleSheet("QSplitter::handle { background-color: #EEF2F6; } QSplitter::handle:hover { background-color: #CBD5E1; }")

        work_pane, self.txt_work_plans = self._build_numbered_pane(
            "工作计划", "", "直接输入工作计划，回车添加下一项..."
        )
        life_pane, self.txt_life_plans = self._build_numbered_pane(
            "生活计划", "", "直接输入生活计划，回车添加下一项..."
        )
        backlog_pane = self._build_backlog_pane()

        upper_split.addWidget(work_pane)
        upper_split.addWidget(life_pane)
        upper_split.addWidget(backlog_pane)
        upper_split.setSizes([410, 350, 340])
        upper_split.setStretchFactor(0, 38)
        upper_split.setStretchFactor(1, 32)
        upper_split.setStretchFactor(2, 30)
        u_lay.addWidget(upper_split)

        # Lower Band: Work Progress | Summary
        lower_card = QFrame()
        lower_card.setObjectName("CleanCard")
        self._apply_soft_shadow(lower_card)
        l_lay = QHBoxLayout(lower_card)
        l_lay.setContentsMargins(0, 0, 0, 0)
        l_lay.setSpacing(0)

        lower_split = QSplitter(Qt.Orientation.Horizontal)
        lower_split.setChildrenCollapsible(False)
        lower_split.setHandleWidth(1)
        lower_split.setStyleSheet("QSplitter::handle { background-color: #EEF2F6; } QSplitter::handle:hover { background-color: #CBD5E1; }")

        prog_pane, self.txt_progress = self._build_numbered_pane(
            "工作进展",
            "",
            "一行记录一项进展、产出或阻塞点（自动记录书写时间，点击左侧时间可修改）...",
            focus_key="progress",
            editor_cls=TimestampTextEdit,
        )
        self.txt_progress.timestamps_changed.connect(self._schedule_autosave)
        sum_pane, self.txt_summary = self._build_text_pane(
            "小结与复盘", "", "总结当天的状态、效率高峰与优化方向...", focus_key="summary"
        )

        lower_split.addWidget(prog_pane)
        lower_split.addWidget(sum_pane)
        lower_split.setSizes([640, 460])
        lower_split.setStretchFactor(0, 58)
        lower_split.setStretchFactor(1, 42)
        l_lay.addWidget(lower_split)

        v_splitter.addWidget(upper_card)
        v_splitter.addWidget(lower_card)
        v_splitter.setSizes([260, 500])
        v_splitter.setStretchFactor(0, 34)
        v_splitter.setStretchFactor(1, 66)

        self.v_splitter = v_splitter
        self.upper_split = upper_split
        self.lower_split = lower_split
        self.upper_card = upper_card
        self.lower_card = lower_card
        self.prog_pane = prog_pane
        self.sum_pane = sum_pane
        lay.addWidget(v_splitter, 1)
        self._refresh_backlog_ui()
        return ws

    def _build_pane_header(self, title: str, hint: str = ""):
        header = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("PaneTitle")
        header.addWidget(title_label)
        header.addStretch()
        hint_label = None
        if hint:
            hint_label = QLabel(hint)
            hint_label.setObjectName("PaneMeta")
            header.addWidget(hint_label)
        return header, hint_label

    def _add_focus_write_button(self, header, key: str):
        if not hasattr(self, "focus_write_buttons"):
            self.focus_write_buttons = {}
        button = QPushButton("放大")
        button.setObjectName("GhostLink")
        button.setFixedHeight(24)
        button.setToolTip("专注放大当前编辑区")
        button.clicked.connect(lambda _=False, name=key: self._toggle_focus_writing(name))
        self.focus_write_buttons[key] = button
        header.addWidget(button)

    def _build_numbered_pane(self, title: str, hint: str, placeholder: str, focus_key=None, editor_cls=NumberedTextEdit):
        pane = QWidget()
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(16, 13, 14, 12)
        lay.setSpacing(6)

        header, _ = self._build_pane_header(title, hint)
        if focus_key:
            self._add_focus_write_button(header, focus_key)
        lay.addLayout(header)

        editor = editor_cls(line_spacing_pct=EDITOR_LINE_SPACING_PCT)
        editor.setPlaceholderText(placeholder)
        editor.textChanged.connect(self._schedule_autosave)
        lay.addWidget(editor, 1)
        return pane, editor

    def _build_text_pane(self, title: str, hint: str, placeholder: str, focus_key=None):
        pane = QWidget()
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(16, 13, 16, 12)
        lay.setSpacing(6)

        header, _ = self._build_pane_header(title, hint)
        if focus_key:
            self._add_focus_write_button(header, focus_key)
        lay.addLayout(header)

        editor = QTextEdit()
        editor.setObjectName("PaperEditor")
        editor.setAcceptRichText(False)
        editor.setPlaceholderText(placeholder)
        editor.textChanged.connect(self._ensure_summary_line_spacing)
        editor.textChanged.connect(self._schedule_autosave)
        lay.addWidget(editor, 1)
        return pane, editor

    def _build_backlog_pane(self) -> QWidget:
        pane = QWidget()
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(5)

        header, self.lbl_backlog_count = self._build_pane_header("待处理工作", "0 项")
        self.btn_completed_backlog = QPushButton("已完成 0")
        self.btn_completed_backlog.setObjectName("GhostLink")
        self.btn_completed_backlog.clicked.connect(self._toggle_completed_backlog)
        header.addWidget(self.btn_completed_backlog)
        lay.addLayout(header)

        self.input_backlog_add = QLineEdit()
        self.input_backlog_add.setObjectName("InlineAdd")
        self.input_backlog_add.setPlaceholderText("+ 回车直接添加长期工作...")
        self.input_backlog_add.returnPressed.connect(self._add_backlog_inline)
        lay.addWidget(self.input_backlog_add)

        self.backlog_scroll = QScrollArea()
        self.backlog_scroll.setWidgetResizable(True)
        self.backlog_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.backlog_list_host = QWidget()
        self.backlog_list_host.setStyleSheet("background: transparent;")
        self.backlog_list_layout = QVBoxLayout(self.backlog_list_host)
        self.backlog_list_layout.setContentsMargins(0, 0, 2, 0)
        self.backlog_list_layout.setSpacing(0)
        self.backlog_scroll.setWidget(self.backlog_list_host)
        lay.addWidget(self.backlog_scroll, 1)
        return pane

    # ---------- Status & Refresh Logic ----------
    def _flash_status(self, message: str):
        self.lbl_status_hint.setText(message)
        self.status_reset_timer.start()

    def load_date_view(self, date_key: str):
        self._loading_ui = True
        self.selected_date = date_key
        qdate = QDate.fromString(date_key, "yyyy-MM-dd")
        if qdate.isValid():
            self.calendar.setSelectedDate(qdate)
            weekday = WEEKDAYS[qdate.dayOfWeek() - 1]
            self.lbl_date_title.setText(f"{date_key}  {weekday}")
        else:
            self.lbl_date_title.setText(date_key)

        is_today = date_key == self.today_key
        if is_today:
            self.lbl_date_badge.setText("今天")
            self.lbl_date_badge.setStyleSheet(
                "background-color: #DBEAFE; color: #1D4ED8; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: 600;"
            )
        elif date_key < self.today_key:
            self.lbl_date_badge.setText("历史回溯")
            self.lbl_date_badge.setStyleSheet(
                "background-color: #FEF3C7; color: #92400E; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: 600;"
            )
        else:
            self.lbl_date_badge.setText("未来计划")
            self.lbl_date_badge.setStyleSheet(
                "background-color: #E0E7FF; color: #4F46E5; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: 600;"
            )
        self.btn_back_today.setVisible(not is_today)
        self.history_banner.setVisible(not is_today)
        self.history_banner_text.setText(f"正在编辑 {date_key} 的记录，所有输入将保存到该日期。")

        rec = self.db.get_record(date_key)
        self._load_plans(rec)
        self.txt_summary.document().setUndoRedoEnabled(False)
        try:
            self.txt_summary.setPlainText(rec["summary"])
            set_editor_line_spacing(self.txt_summary, EDITOR_LINE_SPACING_PCT)
        finally:
            self.txt_summary.document().setUndoRedoEnabled(True)

        self._refresh_focus_ui(rec)
        self._refresh_lamp_ui(animate=False)
        self._refresh_calendar_marks()
        self.lbl_status_hint.setText("已自动保存")
        self._loading_ui = False

    def _refresh_calendar_marks(self):
        self.calendar.set_recorded_dates(self.db.get_recorded_dates())
        self.calendar.set_focus_minutes_map(self.db.get_focus_minutes_map())

    def _refresh_lamp_ui(self, animate: bool = False):
        stats = self.db.get_lamp_stats(self.selected_date)
        current = stats["current_lamps"]
        self.lamp_grid.set_state(current, animate=animate)
        self.achievement_bar.set_state(
            stats["sun_count"], stats["current_moons"], current_lamps=current, animate=animate
        )
        self.lbl_habit_title.setText(stats["habit_name"])
        self.lbl_habit_title.setToolTip(
            f"{stats['habit_name']} · 主打卡 {stats['base_checkins']} 天 + 充能奖励 {stats['bonus_lamps']} 盏"
        )
        self.lbl_stage_badge.setText(f"第 {stats['round_index']} 轮")

        checked = stats["is_checked_on_date"]
        if checked:
            self.btn_checkin.setObjectName("CheckedBtn")
            self.btn_checkin.setText("✓ 当日已点亮（点击撤销）")
        else:
            self.btn_checkin.setObjectName("LampActionBtn")
            next_lamp = current + 1
            if self.selected_date == self.today_key:
                self.btn_checkin.setText(f"点亮今日第 {next_lamp} 盏灯")
            else:
                self.btn_checkin.setText(f"补点 {self.selected_date[5:]} 第 {next_lamp} 盏灯")
        self.btn_checkin.style().unpolish(self.btn_checkin)
        self.btn_checkin.style().polish(self.btn_checkin)

        self.lbl_micro_title.setText(f"⚡ 充能 · {stats['date_micro_count']} 次")
        self.lbl_micro_title.setToolTip(
            f"当日 {stats['date_micro_count']} 次 · 跨天累计 {stats['total_micro']} 次 · 已额外点亮 {stats['bonus_lamps']} 盏灯"
        )
        self.micro_dots.set_filled(stats["micro_remainder"])
        self.lbl_micro_progress.setText(f"{stats['micro_remainder']}/{MICRO_CHECKINS_PER_LAMP}")
        self.btn_micro_undo.setEnabled(stats["date_micro_count"] > 0)

    def _refresh_focus_ui(self, rec: Dict):
        minutes = rec["focus_minutes"]
        level = get_focus_level_info(minutes)
        summary = self.db.get_focus_summary(self.selected_date)
        period_keys = {"day": "today_minutes", "week": "week_minutes", "total": "total_minutes"}
        period_names = {"day": "当日", "week": "本周", "total": "累计"}
        summary_minutes = summary[period_keys[self.focus_period]]
        self.lbl_focus_summary.setText(f"{period_names[self.focus_period]} {format_duration(summary_minutes)}")
        self.lbl_focus_summary.setToolTip(
            f"当日 {format_duration(summary['today_minutes'])} · 本周 {format_duration(summary['week_minutes'])} · 累计 {format_duration(summary['total_minutes'])}"
        )
        self.focus_badge.set_level(level["level"], unlocked=level["level"] > 0)
        self.lbl_focus_level.setText(f"{level['name']} · Lv.{level['level']}")
        if level["next_level"] is None:
            self.lbl_focus_next.setText("已解锁全部宇宙等级")
            self.focus_next_badge.setVisible(False)
            self.lbl_focus_next_name.setVisible(False)
        else:
            self.lbl_focus_next.setText(f"再专注 {level['remaining_minutes']}m →")
            self.focus_next_badge.set_level(level["next_level"], unlocked=True)
            self.focus_next_badge.setVisible(True)
            self.lbl_focus_next_name.setText(level["next_name"])
            self.lbl_focus_next_name.setVisible(True)
        self.focus_progress.setValue(level["progress_pct"])
        self.btn_focus_undo.setEnabled(
            self.last_focus_change is not None and self.last_focus_change[0] == self.selected_date
        )
        self.focus_track.set_minutes(minutes, level["level"])

        for period, button in self.focus_period_buttons.items():
            button.setObjectName("FocusPeriodActiveBtn" if period == self.focus_period else "FocusPeriodBtn")
            button.style().unpolish(button)
            button.style().polish(button)

    # ---------- User Interactions ----------
    def _open_habit_dialog(self):
        dlg = HabitSwitchDialog(self.db, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh_lamp_ui(animate=False)
            self._refresh_calendar_marks()
            self._schedule_cloud_sync()
            self._flash_status(["已修改名称，打卡记录已保留", "已更换习惯，原记录已归档", "已恢复历史习惯"][dlg.mode.currentIndex()])

    def toggle_checkin_for_selected_date(self):
        self._refresh_today()
        res = self.db.toggle_habit_checkin(self.selected_date)
        stats = self.db.get_lamp_stats(self.selected_date)
        total = stats["total_lamps"]
        current = stats["current_lamps"]
        self._refresh_lamp_ui(animate=res["checked"] and self.isVisible())
        self._refresh_calendar_marks()
        self._schedule_cloud_sync()
        if res["checked"]:
            if total > 0 and current == 0:
                self._spawn_charge_effect(self.lamp_grid, label="☀️ 太阳诞生！", milestone=True)
                self._flash_status(f"第 {total // 30} 颗太阳诞生！新一轮点灯已开启。")
            else:
                self._spawn_charge_effect(self.btn_checkin, label="💡 点亮 +1", milestone=False)
                self._flash_status(f"已点亮第 {current} 盏灯，累计总灯数 {total} 盏。")
        else:
            self._flash_status("已撤销本次主打卡，已获得的太阳仍会保留。")

    def quick_charge_once(self, note: str = "", date_key: Optional[str] = None) -> Dict:
        """触发一次充能 +1；窗口隐藏时也可安全从托盘或 macOS 菜单栏调用。"""
        self._refresh_today()
        target_date = date_key or (self.selected_date if self.isVisible() else self.today_key)
        before = self.db.get_lamp_stats(target_date)
        self.db.add_micro_checkin(target_date, note=note.strip())
        after = self.db.get_lamp_stats(target_date)
        gained_lamp = after["bonus_lamps"] > before["bonus_lamps"]
        show_fx = self.isVisible() and target_date == self.selected_date
        self._refresh_lamp_ui(animate=gained_lamp and show_fx)
        self._refresh_calendar_marks()
        self._schedule_cloud_sync()
        if gained_lamp:
            if show_fx:
                self._spawn_charge_effect(self.btn_micro_plus, label="⚡ 能量满格！", milestone=True)
            if after["total_lamps"] > 0 and after["current_lamps"] == 0:
                if show_fx:
                    self._spawn_charge_effect(self.lamp_grid, label="☀️ 太阳诞生！", milestone=True)
                self._flash_status(f"充能满 5 次，第 {after['total_lamps'] // 30} 颗太阳诞生！")
            else:
                if show_fx:
                    self._spawn_charge_effect(self.lamp_grid, label="💡 点亮 +1 灯！", milestone=True)
                self._flash_status(f"充能满 5 次，额外点亮第 {after['current_lamps']} 盏灯！")
        else:
            if show_fx:
                self._spawn_charge_effect(self.btn_micro_plus, label="+1 ⚡", milestone=False)
            self._flash_status(
                f"充能 +1（当日 {after['date_micro_count']} 次 · 能量 {after['micro_remainder']}/{MICRO_CHECKINS_PER_LAMP}）"
            )
        return after

    def _add_micro_checkin(self):
        note = self.input_micro_note.text().strip()
        self.input_micro_note.clear()
        self.quick_charge_once(note=note, date_key=self.selected_date)

    def _undo_micro_checkin(self):
        removed = self.db.undo_last_micro_checkin(self.selected_date)
        if not removed:
            return
        self._refresh_lamp_ui(animate=False)
        self._refresh_calendar_marks()
        self._schedule_cloud_sync()
        self._flash_status("已撤销最近一次充能记录")

    def _open_micro_list_dialog(self):
        dlg = MicroCheckinListDialog(self.db, self.selected_date, self)
        dlg.exec()
        if dlg.changed:
            self._refresh_lamp_ui(animate=False)
            self._refresh_calendar_marks()
            self._schedule_cloud_sync()

    def _on_lamp_clicked(self):
        stats = self.db.get_lamp_stats(self.selected_date)
        self._flash_status(
            f"主打卡 {stats['base_checkins']} 天 + 充能 {stats['total_micro']} 次（奖励 {stats['bonus_lamps']} 盏），总计 {stats['total_lamps']} 盏灯。"
        )

    def _add_backlog_inline(self):
        text = self.input_backlog_add.text().strip()
        if not text:
            return
        self.db.add_backlog_item(text)
        self.input_backlog_add.clear()
        self._refresh_backlog_ui()
        self._schedule_cloud_sync()
        self._flash_status("已添加长期工作项")

    def _refresh_backlog_ui(self):
        while self.backlog_list_layout.count():
            item = self.backlog_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        all_items = self.db.get_backlog_items(include_completed=True)
        active = [item for item in all_items if not item["done"]]
        completed = [item for item in all_items if item["done"]]
        items = all_items if self._show_completed_backlog else active
        self.lbl_backlog_count.setText(f"{len(active)} 项")
        self.btn_completed_backlog.setText(
            "收起已完成" if self._show_completed_backlog else f"已完成 {len(completed)}"
        )
        self.btn_completed_backlog.setVisible(bool(completed) or self._show_completed_backlog)
        if not items:
            empty = QLabel("暂无待处理工作\n在上方输入后回车添加")
            empty.setStyleSheet("font-size: 15px; color: #64748B;")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(0, 16, 0, 0)
            self.backlog_list_layout.addWidget(empty)
        for idx, item in enumerate(items):
            self.backlog_list_layout.addWidget(self._make_backlog_row(item))
            if idx < len(items) - 1:
                div = QFrame()
                div.setObjectName("HDivider")
                self.backlog_list_layout.addWidget(div)
        self.backlog_list_layout.addStretch()

    def _make_backlog_row(self, item: Dict) -> QWidget:
        row = BacklogRow()
        row.setObjectName("BacklogRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(7)

        checkbox = QCheckBox()
        checkbox.setChecked(bool(item["done"]))
        checkbox.setStyleSheet("margin-top: 2px;")
        checkbox.stateChanged.connect(
            lambda state, item_id=item["id"]: self._set_backlog_done(item_id, state == Qt.CheckState.Checked.value)
        )

        text = QLabel(item["text"])
        text.setWordWrap(True)
        text_font = QFont(text.font())
        text_font.setStrikeOut(bool(item["done"]))
        text.setFont(text_font)
        color = "#94A3B8" if item["done"] else "#334155"
        text.setStyleSheet(f"font-size: 16px; color: {color}; background: transparent; border: none;")

        delete = QPushButton("")
        delete.setFixedSize(22, 22)
        delete.setToolTip("删除这项长期工作")
        delete.setAccessibleName("删除这项长期工作")
        delete.setObjectName("RowDeleteBtn")
        delete.clicked.connect(lambda _=False, item_id=item["id"]: self._delete_backlog(item_id))
        row.set_delete_button(delete)

        layout.addWidget(checkbox, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(text, 1)
        layout.addWidget(delete, 0, Qt.AlignmentFlag.AlignTop)
        return row

    def _set_backlog_done(self, item_id: int, done: bool):
        self.db.set_backlog_item_done(item_id, done)
        self._refresh_backlog_ui()
        self._schedule_cloud_sync()
        if done:
            self._last_completed_backlog_id = item_id
            self.btn_undo_backlog.setVisible(True)
            self._flash_status("已完成并归档长期工作项")
        elif self._last_completed_backlog_id == item_id:
            self.btn_undo_backlog.setVisible(False)

    def _toggle_completed_backlog(self):
        self._show_completed_backlog = not self._show_completed_backlog
        self._refresh_backlog_ui()

    def _undo_backlog_done(self):
        if self._last_completed_backlog_id is None:
            return
        self.db.set_backlog_item_done(self._last_completed_backlog_id, False)
        self._last_completed_backlog_id = None
        self.btn_undo_backlog.setVisible(False)
        self._refresh_backlog_ui()
        self._schedule_cloud_sync()
        self._flash_status("已恢复长期工作项")

    def _delete_backlog(self, item_id: int):
        self.db.delete_backlog_item(item_id)
        if self._last_completed_backlog_id == item_id:
            self._last_completed_backlog_id = None
            self.btn_undo_backlog.setVisible(False)
        self._refresh_backlog_ui()
        self._schedule_cloud_sync()

    def _schedule_autosave(self):
        if not self._loading_ui:
            self.lbl_status_hint.setText("正在输入...")
            self.autosave_timer.start()

    def _load_plans(self, rec):
        if plans_to_text(rec["work_plans"]) != self.txt_work_plans.toPlainText():
            self.txt_work_plans.setPlainText(plans_to_text(rec["work_plans"]))
        if plans_to_text(rec["life_plans"]) != self.txt_life_plans.toPlainText():
            self.txt_life_plans.setPlainText(plans_to_text(rec["life_plans"]))
        if rec.get("progress_entries", []) != self.txt_progress.get_entries():
            self.txt_progress.set_entries(rec.get("progress_entries", []))

    def _write_plans(self, rec):
        rec["work_plans"] = text_to_plans(self.txt_work_plans.toPlainText(), rec["work_plans"], "work")
        rec["life_plans"] = text_to_plans(self.txt_life_plans.toPlainText(), rec["life_plans"], "life")
        rec["progress"] = self.txt_progress.toPlainText()
        rec["progress_entries"] = self.txt_progress.get_entries()

    def _save_text_fields(self):
        self.autosave_timer.stop()
        rec = self.db.get_record(self.selected_date)
        before = rec.copy()
        self._write_plans(rec)
        rec["summary"] = self.txt_summary.toPlainText()
        if rec == before:
            if not self._loading_ui:
                self.lbl_status_hint.setText("已自动保存")
            return
        self.db.save_record(self.selected_date, rec)
        self._refresh_calendar_marks()
        if not self._loading_ui:
            self.lbl_status_hint.setText("已自动保存")
            self._schedule_cloud_sync()

    def _ensure_summary_line_spacing(self):
        if getattr(self, "_summary_formatting", False) or self._loading_ui:
            return
        block = self.txt_summary.document().firstBlock()
        while block.isValid():
            if int(block.blockFormat().lineHeight()) != EDITOR_LINE_SPACING_PCT:
                break
            block = block.next()
        else:
            return
        self._summary_formatting = True
        try:
            cursor = QTextCursor(self.txt_summary.document())
            cursor.joinPreviousEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            block_format = QTextBlockFormat()
            block_format.setLineHeight(EDITOR_LINE_SPACING_PCT, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.mergeBlockFormat(block_format)
            cursor.endEditBlock()
        finally:
            self._summary_formatting = False

    def _update_calendar_month_title(self, year: int, month: int):
        self.lbl_month_title.setText(f"{year}年{month}月")

    def _change_selected_date(self, days: int):
        self._save_text_fields()
        selected = date.fromisoformat(self.selected_date) + timedelta(days=days)
        self.load_date_view(selected.isoformat())

    def _go_to_today(self):
        self._refresh_today()
        self._save_text_fields()
        self.load_date_view(self.today_key)

    def _toggle_focus_writing(self, key: str):
        if self._focused_pane == key:
            self._focused_pane = None
            self.upper_card.show()
            self.prog_pane.show()
            self.sum_pane.show()
            if self._pre_focus_states:
                self.v_splitter.restoreState(self._pre_focus_states["vertical"])
                self.upper_split.restoreState(self._pre_focus_states["upper"])
                self.lower_split.restoreState(self._pre_focus_states["lower"])
            self._pre_focus_states = None
        else:
            if self._focused_pane is None:
                self._pre_focus_states = {
                    "vertical": self.v_splitter.saveState(),
                    "upper": self.upper_split.saveState(),
                    "lower": self.lower_split.saveState(),
                }
            self._focused_pane = key
            self.upper_card.hide()
            self.prog_pane.setVisible(key == "progress")
            self.sum_pane.setVisible(key == "summary")
        for name, button in self.focus_write_buttons.items():
            active = name == self._focused_pane
            button.setObjectName("FocusWriteActiveBtn" if active else "GhostLink")
            button.setText("还原" if active else "放大")
            button.setToolTip("还原编辑区" if active else "专注放大当前编辑区")
            button.style().unpolish(button)
            button.style().polish(button)

    def _view_splits(self):
        return {"vertical": self.v_splitter, "upper": self.upper_split, "lower": self.lower_split}

    def save_view_state(self):
        self.settings.setValue("geometry", self.saveGeometry())
        states = self._pre_focus_states or {k: v.saveState() for k, v in self._view_splits().items()}
        for name, state in states.items():
            self.settings.setValue(f"splitter/{name}", state)
        self.settings.sync()

    def _restore_view_state(self):
        geometry = self.settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        for name, splitter in self._view_splits().items():
            state = self.settings.value(f"splitter/{name}")
            if state is not None:
                splitter.restoreState(state)
        if not any(screen.availableGeometry().intersects(self.frameGeometry()) for screen in QApplication.screens()):
            self.move(40, 40)

    # ---------- Focus ledger ----------
    def _set_focus_period(self, period: str):
        self.focus_period = period
        self._refresh_focus_ui(self.db.get_record(self.selected_date))

    def _adjust_focus_minutes(self, delta: int):
        current = self.db.get_record(self.selected_date)["focus_minutes"]
        self._set_focus_minutes(current + delta)

    def _open_focus_entry_dialog(self):
        current = self.db.get_record(self.selected_date)["focus_minutes"]
        dialog = FocusEntryDialog(current, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        is_add, minutes = dialog.values()
        self._set_focus_minutes(self.db.get_record(self.selected_date)["focus_minutes"] + minutes if is_add else minutes)

    def _set_focus_minutes(self, minutes: int, record_undo: bool = True, *, day=None):
        day = day or self.selected_date
        rec = self.db.get_record(day)
        previous = rec["focus_minutes"]
        updated = max(0, int(minutes))
        if updated == previous:
            return
        if record_undo:
            self.last_focus_change = (day, previous)
        rec["focus_minutes"] = updated
        self.db.save_record(day, rec)
        self._refresh_focus_ui(rec if day == self.selected_date else self.db.get_record(self.selected_date))
        self._refresh_calendar_marks()
        self._schedule_cloud_sync()
        self._flash_status(f"已记录 {day} 专注 {format_duration(updated)}")

    def _undo_focus_change(self):
        if self.last_focus_change is None or self.last_focus_change[0] != self.selected_date:
            return
        previous = self.last_focus_change[1]
        self.last_focus_change = None
        self._set_focus_minutes(previous, record_undo=False)
        self._flash_status("已撤销上次专注时长修改")

    def _on_calendar_clicked(self, qdate: QDate):
        self._save_text_fields()
        self.load_date_view(qdate.toString("yyyy-MM-dd"))

    # ---------- Cloud Sync ----------
    def _is_auto_sync_ready(self) -> bool:
        url = str(self.settings.value("sync/url", "")).strip()
        auto = self.settings.value("sync/auto", True, type=bool)
        return bool(url and auto)

    def _refresh_sync_button_state(self, state: str = "idle", detail: str = ""):
        url = str(self.settings.value("sync/url", "")).strip()
        if not url:
            self.btn_cloud_sync.setObjectName("")
            self.btn_cloud_sync.setText("云同步")
            self.btn_cloud_sync.setToolTip("配置 Cloudflare 云同步与手机网页随手记")
        elif state == "syncing":
            self.btn_cloud_sync.setObjectName("")
            self.btn_cloud_sync.setText("同步中...")
        elif state == "error":
            self.btn_cloud_sync.setObjectName("SyncBtnErr")
            self.btn_cloud_sync.setText("同步异常")
            self.btn_cloud_sync.setToolTip(f"云同步失败：{detail}\n点击打开同步设置")
        else:
            last = str(self.settings.value("sync/last_sync_display", ""))
            self.btn_cloud_sync.setObjectName("SyncBtnOk" if last else "")
            self.btn_cloud_sync.setText("已同步" if last else "云同步")
            self.btn_cloud_sync.setToolTip(
                f"上次同步：{last}\n点击打开云同步设置或立即同步" if last else "已配置云同步，点击立即同步"
            )
        self.btn_cloud_sync.style().unpolish(self.btn_cloud_sync)
        self.btn_cloud_sync.style().polish(self.btn_cloud_sync)

    def _open_cloud_sync_dialog(self):
        dlg = CloudSyncDialog(self.settings, self._trigger_cloud_sync, self)
        dlg.exec()
        if self._is_auto_sync_ready():
            if not self.sync_poll_timer.isActive():
                self.sync_poll_timer.start()
        else:
            self.sync_poll_timer.stop()
        self._refresh_sync_button_state()

    def _schedule_cloud_sync(self):
        if self._is_auto_sync_ready():
            self.sync_debounce_timer.start()

    def _trigger_cloud_sync(self, manual: bool = False):
        if not manual and not self._is_auto_sync_ready():
            return
        url = str(self.settings.value("sync/url", "")).strip()
        token = str(self.settings.value("sync/token", "")).strip()
        if not url:
            return
        if self._sync_worker is not None:
            self._sync_pending_after_current = True
            return
        if not self._loading_ui and self.autosave_timer.isActive():
            self._save_text_fields()

        self._refresh_sync_button_state("syncing")
        payload = self.db.export_sync_payload()
        last_sync_at = str(self.settings.value("sync/last_sync_at", ""))
        worker = SyncWorker(url, token, payload, last_sync_at=last_sync_at, parent=self)
        worker.finished.connect(worker.deleteLater)
        worker.succeeded.connect(lambda res, is_manual=manual: self._on_sync_succeeded(res, is_manual))
        worker.failed.connect(lambda err, is_manual=manual: self._on_sync_failed(err, is_manual))
        self._sync_worker = worker
        worker.start()

    def _on_sync_succeeded(self, result: Dict, manual: bool):
        self._sync_worker = None
        if self.autosave_timer.isActive() and not self._loading_ui:
            self._save_text_fields()
        remote_data = result.get("data") or {}
        changed = self.db.merge_sync_payload(remote_data)
        server_time = str(result.get("server_time") or "")
        if server_time:
            self.settings.setValue("sync/last_sync_at", server_time)
        now_display = QDate.currentDate().toString("MM-dd") + " " + datetime.now().strftime("%H:%M:%S")
        self.settings.setValue("sync/last_sync_display", now_display)
        self.settings.sync()
        self._refresh_sync_button_state("ok")

        if changed:
            self._refresh_after_remote_merge()
            self._flash_status("云同步完成，已合并远端更新")
        elif manual:
            self._flash_status("云同步完成，已是最新")

        if self._sync_pending_after_current:
            self._sync_pending_after_current = False
            self.sync_debounce_timer.start()

    def _on_sync_failed(self, error_msg: str, manual: bool):
        self._sync_worker = None
        self._refresh_sync_button_state("error", error_msg)
        if manual:
            self._flash_status(f"同步失败：{error_msg}")

    def _refresh_after_remote_merge(self):
        self._refresh_lamp_ui(animate=False)
        self._refresh_backlog_ui()
        self._refresh_calendar_marks()
        rec = self.db.get_record(self.selected_date)
        self._refresh_focus_ui(rec)
        # Only reload text editors if the user is not mid-typing debounce
        if not self.autosave_timer.isActive():
            self._loading_ui = True
            try:
                self._load_plans(rec)
                if rec["summary"] != self.txt_summary.toPlainText():
                    self.txt_summary.document().setUndoRedoEnabled(False)
                    try:
                        self.txt_summary.setPlainText(rec["summary"])
                        set_editor_line_spacing(self.txt_summary, EDITOR_LINE_SPACING_PCT)
                    finally:
                        self.txt_summary.document().setUndoRedoEnabled(True)
            finally:
                self._loading_ui = False

    # ---------- Export & Copy ----------
    def _export_all_txt(self):
        self._save_text_fields()
        content = self.db.build_all_records_txt()
        default_name = f"{APP_DISPLAY_NAME}_全部记录_{self.today_key}.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出全部记录为 TXT（供 AI 复盘）", default_name, "Text Files (*.txt)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            QMessageBox.information(self, "导出成功", f"已将全部历史记录导出至：\n{path}")

    def _copy_current_day(self):
        self._save_text_fields()
        rec = self.db.get_record(self.selected_date)
        level = get_focus_level_info(rec["focus_minutes"])
        stats = self.db.get_lamp_stats(self.selected_date)
        lines = [
            f"# 每日工作记录 ({self.selected_date})",
            f"\n## 🌌 专注统计\n{format_duration(rec['focus_minutes'])} · {level['icon']} {level['name']} · Lv.{level['level']}",
            f"\n## 💡 习惯打卡\n主打卡：{'已点亮' if stats['is_checked_on_date'] else '未打卡'} · 充能：{stats['date_micro_count']} 次（能量 {stats['micro_remainder']}/{MICRO_CHECKINS_PER_LAMP}）",
            *(
                [f"- {line}" for line in micro_checkin_lines(stats["date_micro_items"])]
                if stats["date_micro_items"]
                else []
            ),
            "\n## 💼 工作计划",
            *(numbered_plan_lines(rec["work_plans"]) or ["无"]),
            "\n## 🏠 生活计划",
            *(numbered_plan_lines(rec["life_plans"]) or ["无"]),
            "\n## 📈 其他进展",
            *(timestamped_progress_lines(rec.get("progress_entries", []), rec["progress"]) or ["无"]),
            f"\n## 📝 小结\n{rec['summary'].strip() or '无'}",
        ]
        QApplication.clipboard().setText("\n".join(lines))
        self._flash_status(f"已复制 {self.selected_date} 的当日记录到剪贴板")

    def closeEvent(self, event):
        if getattr(self, "_quitting", False):
            event.accept()
            return
        if self.autosave_timer.isActive():
            self._save_text_fields()
        self.save_view_state()
        event.ignore()
        self.hide_to_tray_requested.emit()
