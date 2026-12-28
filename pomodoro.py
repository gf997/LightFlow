"""Local focus timer. The existing focus ledger owns all completed minutes."""
from datetime import date
from math import ceil
from time import monotonic

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QFrame, QMessageBox, QSizePolicy, QSlider, QSpinBox,
)

from timer_sounds import AlertPlayer, LENGTHS, SOUNDS, repeat_count, sound_duration
from mac_checkin import HabitCard, RollingLabel
from mac_style import box, button, label, mark, system_font

MODES = ("专注", "短休息", "长休息")
KEYS = ("focus", "short", "long")
DEFAULTS = (25, 5, 15)


class TimerPreferences(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.setWindowTitle("专注计时设置")
        self.setMinimumWidth(390)
        col = box(self, (22, 18, 22, 18), 15, True)
        col.addWidget(label("番茄钟", "PaneTitle"))
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.inputs = []
        for name, value in zip(MODES, owner.minutes):
            spin = QSpinBox()
            spin.setRange(1, 99)
            spin.setSuffix(" 分钟")
            spin.setValue(value)
            spin.setMinimumWidth(124)
            spin.setMinimumHeight(27)
            self.inputs.append(spin)
            form.addRow(name, spin)
        self.sounds = QComboBox()
        for title, sound in SOUNDS.items():
            self.sounds.addItem(title, sound)
        self.sounds.setCurrentIndex(max(0, self.sounds.findData(owner.sound)))
        row = box(gap=8)
        row.addWidget(self.sounds, 1)
        self.player = AlertPlayer(self)
        self.preview = button("试听", action=self._preview)
        self.preview.setFixedWidth(66)
        self.player.playing.connect(lambda active: self.preview.setText("停止" if active else "试听"))
        row.addWidget(self.preview)
        form.addRow("结束提示音", row)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(owner.volume)
        self.volume.setAccessibleName("提示音量")
        self.percent = label()
        self.percent.setFixedWidth(46)
        self.percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        levels = box(gap=10)
        levels.addWidget(self.volume, 1)
        levels.addWidget(self.percent)
        form.addRow("提示音量", levels)
        self.length = QComboBox()
        for seconds in LENGTHS:
            self.length.addItem(f"约 {seconds} 秒" if seconds else "单次", seconds)
        self.length.setCurrentIndex(self.length.findData(owner.seconds))
        form.addRow("响铃时长", self.length)
        self.sounds.currentIndexChanged.connect(self._update_lengths)
        self._update_lengths()
        self.sounds.currentIndexChanged.connect(self._sync_options)
        self.length.currentIndexChanged.connect(self._sync_options)
        self.volume.valueChanged.connect(self._sync_options)
        self.finished.connect(lambda: self.player.stop())
        owner.player.playing.connect(self._sync_options)
        self._sync_options()
        col.addLayout(form)
        col.addWidget(label("完成专注后自动休息，每四轮长休息一次。\n时长调整从下一次计时生效。"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        col.addWidget(buttons)

    def _update_lengths(self):
        duration = sound_duration(self.sounds.currentData())
        for i, seconds in enumerate(LENGTHS[1:], 1):
            count = f"（{repeat_count(seconds, duration)} 次）" if duration else ""
            self.length.setItemText(i, f"约 {seconds} 秒{count}")

    def _sync_options(self):
        self.player.stop()
        enabled = bool(self.sounds.currentData())
        self.percent.setText(f"{self.volume.value()}%" if enabled else "静音")
        self.volume.setEnabled(enabled)
        self.length.setEnabled(enabled)
        self.preview.setEnabled(enabled and self.volume.value() > 0 and not self.parent().player.active())

    def _preview(self):
        if self.player.active():
            self.player.stop()
        else:
            self.player.play(self.sounds.currentData(), self.volume.value(), self.length.currentData())


class PomodoroCard(HabitCard):
    focus_finished = Signal(str, int)
    notice = Signal(str)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.minutes = [
            min(99, max(1, settings.value("timer/" + k, default, type=int)))
            for k, default in zip(KEYS, DEFAULTS)
        ]
        self.sound = settings.value("timer/sound", "Glass", type=str)
        self.volume = max(0, min(100, settings.value("timer/volume", 80, type=int)))
        self.seconds = settings.value("timer/seconds", 6, type=int)
        if self.seconds not in LENGTHS:
            self.seconds = 6
        self.player = AlertPlayer(self)
        self.completed = settings.value("timer/completed", 0, type=int) % 4
        self.deadline = None
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

        col = box(self, vertical=True)
        header = box(gap=6)
        icon = label()
        icon.glyph = ("timer", "#546276")
        icon.setFixedSize(18, 18)
        header.addWidget(icon)
        self.title = label("专注计时", "PaneTitle")
        header.addWidget(self.title)
        header.addStretch()
        self.bell = button("", "bell", "设置时长与提示音", self.configure, "Small", 16, "normal", 24)
        header.addWidget(self.bell)
        col.addLayout(header)
        segments = QFrame()
        segments.setObjectName("Segments")
        tabs = box(segments, (2, 2, 2, 2), 1)
        self.group = QButtonGroup(self)
        for i, name in enumerate(MODES):
            tab = button(name, style="ClockTab", height=22)
            tab.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            tab.setCheckable(True)
            self.group.addButton(tab, i)
            tabs.addWidget(tab, 1)
        self.group.idClicked.connect(self.select)
        col.addWidget(segments)
        self.clock = RollingLabel(42, QFont.Weight.DemiBold, "RingValue")
        self.clock.animation.setDuration(200)
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        col.addWidget(self.clock, 1)
        actions = box(gap=9)
        self.action = button("开始专注", action=self.toggle, style="ClockAction", height=32)
        self.reset_btn = button("", "arrow.counterclockwise", "重置本轮计时", self.reset,
                                "ClockReset", 15, "normal", 32)
        actions.addStretch()
        actions.addWidget(self.action)
        actions.addWidget(self.reset_btn)
        actions.addStretch()
        col.addLayout(actions)
        self.fit(False, False)
        self.mode = settings.value("timer/mode", 0, type=int) % 3
        self.reset()
        remaining = settings.value("timer/remaining", 0, type=float)
        duration = settings.value("timer/duration", 0, type=int)
        if 1 <= duration <= 99 and 0 < remaining <= duration * 60:
            self.duration = duration
            self.remaining = remaining
            self.started = True
            self.refresh()
        settings.remove("timer/remaining")
        self.player.playing.connect(self._update_bell)
        self._update_bell()

    def fit(self, narrow, compact):
        margin = 8 if narrow else 16
        self.layout().setContentsMargins(margin, 6 if compact else 12, margin, 9 if compact else 15)
        self.layout().setSpacing(2 if compact else 6)
        self.clock.setFont(system_font(32 if compact or narrow else 43, QFont.Weight.DemiBold, tabular=True))
        self.action.setFixedSize(100 if narrow else 120, 30 if compact else 34)
        self.action.setFont(system_font(13 if narrow else 14, QFont.Weight.DemiBold))
        self.reset_btn.setFixedSize(self.action.height(), self.action.height())

    def _update_bell(self, playing=False):
        name = "bell" if self.sound and self.volume else "bell.slash"
        mark(self.bell, "bell.fill" if playing else name, 16, "charge" if playing else "normal")
        tip = "停止响铃" if playing else "设置时长与提示音"
        self.bell.setToolTip(tip)
        self.bell.setAccessibleName(tip)

    def configure(self):
        if self.player.active():
            self.player.stop()
            return
        dlg = TimerPreferences(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.minutes = [spin.value() for spin in dlg.inputs]
            self.sound = dlg.sounds.currentData()
            for key, minutes in zip(KEYS, self.minutes):
                self.settings.setValue("timer/" + key, minutes)
            self.volume = dlg.volume.value()
            self.seconds = dlg.length.currentData()
            self.settings.setValue("timer/volume", self.volume)
            self.settings.setValue("timer/seconds", self.seconds)
            self.settings.setValue("timer/sound", self.sound)
            self._update_bell()
            if not self.started:
                self.reset()
        dlg.deleteLater()

    def select(self, mode):
        if mode == self.mode:
            return
        if self.mode == 0 and self.started:
            self.group.button(0).setChecked(True)
            answer = QMessageBox.question(self, "切换到休息？", "本轮专注尚未完成，切换后不会计入专注时间。",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes or self.mode != 0:
                return
        self.mode = mode
        self.reset()

    def reset(self):
        # Timer controls affect the new round. The bell stops the previous round's alert.
        self.timer.stop()
        self.deadline = None
        self.started = False
        self.duration = self.minutes[self.mode]
        self.remaining = self.duration * 60
        self.refresh()

    def refresh(self):
        self.group.button(self.mode).setChecked(True)
        running = self.deadline is not None
        prefix = "暂停" if running else "继续" if self.started else "开始"
        self.action.setText(" " + prefix + ("休息" if self.mode else "专注"))
        mark(self.action, "pause.fill" if running else "play.fill", 13, "white")
        self.title.setToolTip(f"本组已完成 {self.completed} / 4 轮专注")
        self.setToolTip(self.title.toolTip())
        self._display(self.remaining, False)

    def _display(self, seconds, animate=True):
        whole = max(0, ceil(seconds))
        m, s = divmod(whole, 60)
        self.clock.set_value(whole, f"{m:02d}:{s:02d}", animate=animate)

    def toggle(self):
        if self.deadline is None:
            self.started = True
            self.deadline = monotonic() + self.remaining
            self.timer.start()
        else:
            self.remaining = self.deadline - monotonic()
            if self.remaining <= 0:
                self.tick()
                return
            self.timer.stop()
            self.deadline = None
        self.refresh()

    def tick(self):
        # Read an absolute deadline so late GUI callbacks never accumulate drift.
        if self.deadline is None:
            return
        left = self.deadline - monotonic()
        if left > 0:
            self._display(left)
            return
        self.timer.stop()
        self.deadline = None
        if self.mode == 0:
            day = date.today().isoformat()
            self.focus_finished.emit(day, self.duration)
            self.completed = (self.completed + 1) % 4
            self.settings.setValue("timer/completed", self.completed)
            self.mode = 1 if self.completed else 2
            self.notice.emit(f"专注 {self.duration} 分钟已计入 {day}，开始{MODES[self.mode]}")
            self.reset()
            self.toggle()
        else:
            self.mode = 0
            self.reset()
            self.notice.emit("休息结束，可以开始下一轮专注")
        self.player.play(self.sound, self.volume, self.seconds)
        QApplication.alert(self.window(), 3000)

    def save_on_quit(self):
        # An explicit quit pauses the timer. Never credit time while the app is closed.
        if self.deadline is not None:
            self.toggle()
        self.player.stop()
        self.settings.setValue("timer/mode", self.mode)
        self.settings.setValue("timer/duration", self.duration)
        self.settings.setValue("timer/remaining", self.remaining if self.started else 0)
        self.settings.sync()
