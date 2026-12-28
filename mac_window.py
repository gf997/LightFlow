"""Mac-specific presentation. All database writes and synchronization stay in MainWindow."""

from PySide6.QtCore import QDate, QEvent, QLocale, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeySequence,
    QPainter,
    QPalette,
    QShortcut,
    QTextCharFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableView,
    QTextEdit,
    QToolTip,
    QWidget,
    QWidgetAction,
)

from cosmic_widget import CosmicBadgeWidget, CosmicTrackWidget, level_ink
from database import COSMIC_LEVELS, format_duration, get_focus_level_info
from mac_checkin import ChargeMeter, CheckButton, HabitCard, ProgressRing, RollingLabel
from pomodoro import PomodoroCard
from mac_style import (
    AMBER,
    box,
    button,
    color,
    label,
    mark,
    refresh_symbol,
    rule,
    sheet,
    symbol,
    system_font,
)
from main_window import WEEKDAYS, MainWindow, RecordCalendarWidget
from plan_board import PlanBoard


class Calendar(RecordCalendarWidget):
    def __init__(self):
        super().__init__()
        self.setLocale(QLocale("zh_CN"))
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setFixedHeight(187)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.table = self.findChild(QTableView)
        self.table.viewport().installEventFilter(self)
        self.table.setFont(system_font(11, QFont.Weight.Medium))
        self.day_font = system_font(12, tabular=True)
        self.selected_font = system_font(12, QFont.Weight.DemiBold, tabular=True)
        self.activated.connect(self._activate)

    def _activate(self, day):
        if self.window().selected_date != day.toString("yyyy-MM-dd"):
            self.clicked.emit(day)

    def refresh(self):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color("#71717a", "#b3b3ba")))
        fmt.setBackground(Qt.GlobalColor.transparent)
        self.setHeaderTextFormat(fmt)
        for day in Qt.DayOfWeek:
            self.setWeekdayTextFormat(day, fmt)
        self.updateCells()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ToolTip and hasattr(self, "table") and obj is self.table.viewport():
            index = self.table.indexAt(event.pos())
            if index.isValid() and index.row() > 0:
                first = QDate(self.yearShown(), self.monthShown(), 1)
                offset = (first.dayOfWeek() - 1) or 7
                day = first.addDays((index.row() - 1) * 7 + index.column() - offset)
                key = day.toString("yyyy-MM-dd")
                mins = self.focus_minutes_map.get(key, 0)
                QToolTip.showText(
                    event.globalPos(),
                    f"{key}   专注 {format_duration(mins)} · {get_focus_level_info(mins)['name']}",
                    obj,
                )
            else:
                QToolTip.hideText()
            return True
        return super().eventFilter(obj, event)

    def paintCell(self, painter, rect, qdate):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = qdate == self.selectedDate()
        today = qdate == QDate.currentDate()
        record = qdate.toString("yyyy-MM-dd") in self.recorded_dates
        same = qdate.month() == self.monthShown()
        ink = color("#28282f", "#efeff3") if same else color("#a2a2ac", "#81818b")
        if today:
            ink = color("#c46a09", "#ffb461")
        r = QRectF(rect)
        center = r.center()
        painter.setPen(Qt.PenStyle.NoPen)
        if active:
            painter.setBrush(QColor("#d7811d"))
            painter.drawRoundedRect(QRectF(center.x() - 12, center.y() - 12, 24, 24), 6, 6)
            ink = "white"
        painter.setFont(self.selected_font if active or today else self.day_font)
        painter.setPen(QColor(ink))
        painter.drawText(r.translated(0, -1 if record else 0), Qt.AlignmentFlag.AlignCenter, str(qdate.day()))
        if record:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("white" if active else "#e58d35"))
            painter.drawEllipse(center + QPointF(0, 8.8), 1.45, 1.45)
        painter.restore()


class MacWindow(MainWindow):
    def _build_ui(self):
        self.setWindowTitle("LightFlow")
        self.setMinimumSize(914, 650)
        self.resize(1220, 800)
        self.expanded = (
            hasattr(Qt.WindowType, "ExpandedClientAreaHint") and QApplication.platformName() == "cocoa"
        )
        if self.expanded:
            self.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
            self.setWindowFlags(
                self.windowFlags()
                | Qt.WindowType.ExpandedClientAreaHint
                | Qt.WindowType.NoTitleBarBackgroundHint
            )
        self.focus_write_buttons = {}
        self._sidebar_pref = True
        self.root = box(self, (0, 0, 0, 0), 0)
        self.rail = self._rail()
        self.root.addWidget(self.rail)
        content = QWidget()
        self.body = box(content, (20, 0, 20, 18), 0, True)
        self.root.addWidget(content, 1)
        self._toolbar()
        self._habit()
        self._editors()
        self._refresh_backlog_ui()
        self._appearance()
        self.status_reset_timer.timeout.connect(lambda: self.lbl_status_hint.setToolTip(""))
        QApplication.styleHints().colorSchemeChanged.connect(self._theme_change)
        QApplication.instance().paletteChanged.connect(self._theme_change)
        self._escape = QShortcut(QKeySequence("Esc"), self)
        self._escape.activated.connect(self._leave_focus)

    def _theme_change(self, *args):
        QTimer.singleShot(0, self._appearance)

    def _appearance(self):
        style = sheet()
        if self.styleSheet() != style:
            self.setStyleSheet(style)
        self.hero.update()
        self.lamp_grid.update()
        self._color_focus_level()
        self.calendar.refresh()
        for btn in self.findChildren(QPushButton):
            if hasattr(btn, "glyph"):
                refresh_symbol(btn)
        for item in self.findChildren(QLabel):
            if hasattr(item, "glyph"):
                name, tint = item.glyph
                if tint in ("#506075", "#c3c9d2", "#546276", "#556579"):
                    tint = color("#506075", "#c3c9d2")
                item.setPixmap(symbol(name, tint, item.width()).pixmap(item.size(), self.devicePixelRatioF()))
        for field in self.findChildren(QTextEdit) + self.findChildren(QLineEdit):
            pal = field.palette()
            pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(color("#85858e", "#a4a4ae")))
            field.setPalette(pal)

    def _rail(self):
        rail = QFrame()
        rail.setObjectName("Rail")
        rail.setFixedWidth(264)
        col = box(rail, (17, 38 if self.expanded else 14, 17, 12), 0, True)
        month = box(gap=2)
        self.lbl_month_title = label("", "Heading")
        month.addWidget(self.lbl_month_title, 1)
        self.calendar = Calendar()
        for glyph, tip, fn in [
            ("chevron.left", "上个月", self.calendar.showPreviousMonth),
            ("chevron.right", "下个月", self.calendar.showNextMonth),
        ]:
            month.addWidget(button("", glyph, tip, fn, "Small", 13, height=26))
        col.addLayout(month)
        col.addSpacing(4)
        self.calendar.clicked.connect(self._on_calendar_clicked)
        self.calendar.currentPageChanged.connect(self._update_calendar_month_title)
        self._update_calendar_month_title(self.calendar.yearShown(), self.calendar.monthShown())
        col.addWidget(self.calendar)
        col.addSpacing(12)
        col.addWidget(rule())
        col.addSpacing(16)
        row = box(gap=4)
        row.addWidget(label("专注统计", "Heading"))
        row.addStretch()
        seg = QFrame()
        seg.setObjectName("Segments")
        buttons = box(seg, (2, 2, 2, 2), 1)
        self.group = QButtonGroup(self)
        self.focus_period_buttons = {}
        for key, title in [("day", "当日"), ("week", "本周"), ("total", "累计")]:
            btn = button(title, action=lambda _, k=key: self._set_focus_period(k), style="Segment", height=22)
            btn.setCheckable(True)
            self.group.addButton(btn)
            self.focus_period_buttons[key] = btn
            buttons.addWidget(btn)
        row.addWidget(seg)
        col.addLayout(row)
        col.addSpacing(9)
        duration = box(gap=5)
        self.lbl_focus_summary = RollingLabel(26, role="Duration")
        self.focus_level = 0
        self.lbl_focus_level = button("专注等级", tip="查看全部专注等级", action=self._show_levels,
                                      style="Level", height=25)
        self.lbl_focus_level.setFont(system_font(12, QFont.Weight.DemiBold))
        self.btn_focus_undo = button(
            "", "arrow.uturn.backward", "撤销专注时长修改", self._undo_focus_change, "Small", 14, height=24
        )
        duration.addWidget(self.lbl_focus_summary)
        duration.addStretch()
        duration.addWidget(self.lbl_focus_level)
        duration.addWidget(self.btn_focus_undo)
        col.addLayout(duration)
        col.addSpacing(7)
        self.focus_progress = QProgressBar()
        self.focus_progress.setFixedHeight(4)
        self.focus_progress.setTextVisible(False)
        col.addWidget(self.focus_progress)
        col.addSpacing(7)
        self.lbl_focus_next = label()
        col.addWidget(self.lbl_focus_next)
        self.focus_track = CosmicTrackWidget(preview_locked=True)
        self.focus_track.clicked.connect(self._show_levels)
        self.focus_track.setCursor(Qt.CursorShape.PointingHandCursor)
        self.focus_track.setFixedHeight(27)
        col.addSpacing(4)
        col.addWidget(self.focus_track)
        col.addSpacing(7)
        quick = box(gap=4)
        for title, delta in [("+25m", 25), ("+50m", 50), ("+1h", 60)]:
            quick.addWidget(
                button(
                    title,
                    tip=f"为所选日期增加 {delta} 分钟",
                    action=lambda _, d=delta: self._adjust_focus_minutes(d),
                    style="Quick",
                ),
                1,
            )
        more = button("", "ellipsis", "减少或自定义专注时长", style="Quick", size=15, height=28)
        more.setFixedWidth(35)
        self.focus_menu = QMenu(self)
        self.focus_menu.addAction("减去 25 分钟", lambda: self._adjust_focus_minutes(-25))
        self.focus_menu.addAction("自定义时长…", self._open_focus_entry_dialog)
        more.clicked.connect(lambda: self.focus_menu.popup(more.mapToGlobal(more.rect().bottomLeft())))
        quick.addWidget(more)
        col.addLayout(quick)
        col.addSpacing(18)
        col.addWidget(rule())
        col.addSpacing(14)
        todo = box(gap=4)
        todo.addWidget(label("长期待办", "Heading"))
        self.lbl_backlog_count = label()
        todo.addWidget(self.lbl_backlog_count)
        todo.addStretch()
        self.btn_undo_backlog = button(
            "", "arrow.uturn.backward", "撤回完成", self._undo_backlog_done, "Small", 14, height=24
        )
        self.btn_undo_backlog.hide()
        todo.addWidget(self.btn_undo_backlog)
        self.btn_completed_backlog = button(
            "已完成", action=self._toggle_completed_backlog, style="GhostLink", height=24
        )
        todo.addWidget(self.btn_completed_backlog)
        col.addLayout(todo)
        col.addSpacing(8)
        self.input_backlog_add = QLineEdit()
        self.input_backlog_add.setPlaceholderText("新增待办")
        self.input_backlog_add.returnPressed.connect(self._add_backlog_inline)
        add = self.input_backlog_add.addAction(
            symbol("plus", "#8793a4", 16), QLineEdit.ActionPosition.LeadingPosition
        )
        add.setText("添加待办")
        add.triggered.connect(self._add_backlog_inline)
        col.addWidget(self.input_backlog_add)
        col.addSpacing(7)
        self.backlog_scroll = QScrollArea()
        self.backlog_scroll.setWidgetResizable(True)
        self.backlog_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.backlog_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.backlog_list_host = QWidget()
        self.backlog_list_layout = box(self.backlog_list_host, vertical=True)
        self.backlog_scroll.setWidget(self.backlog_list_host)
        col.addWidget(self.backlog_scroll, 1)
        self.summary_btn = button(
            "统计", "chart.bar", "查看打卡与专注统计", self._show_summary, "LevelList", 15, height=26
        )
        col.addWidget(rule())
        col.addSpacing(3)
        col.addWidget(self.summary_btn, 0, Qt.AlignmentFlag.AlignLeft)
        return rail

    def _color_focus_level(self):
        ink = level_ink(self.focus_level)
        r, g, b, _ = QColor(ink).getRgb()
        self.lbl_focus_level.setStyleSheet(
            f"QPushButton#Level {{color:{ink};background:rgba({r},{g},{b},0.12);border-radius:7px;}}"
            f"QPushButton#Level:hover {{background:rgba({r},{g},{b},0.21);}}"
        )
        self.focus_progress.setStyleSheet(f"QProgressBar::chunk {{background:{ink};border-radius:2px;}}")
        self.focus_track.update()

    def _show_levels(self):
        menu = QMenu(self)
        action = QWidgetAction(menu)
        panel = QWidget()
        col = box(panel, (12, 7, 12, 7), 5, True)
        col.addWidget(label("当日专注等级", "Heading"))
        for tier in COSMIC_LEVELS[1:]:
            level = tier["level"]
            row = box(gap=9)
            badge = CosmicBadgeWidget(29)
            badge.set_level(level)
            row.addWidget(badge)
            name = label(f"Lv.{level}  {tier['name']}", "LevelName")
            name.setStyleSheet(f"color:{level_ink(level)};font-weight:600;")
            row.addWidget(name)
            row.addStretch()
            row.addWidget(label(format_duration(tier["min_minutes"])))
            status = label("当前" if level == self.focus_level else "已解锁" if level < self.focus_level else "未解锁")
            if level == self.focus_level:
                status.setStyleSheet(f"color:{level_ink(level)};font-weight:600;")
            status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status.setFixedWidth(45)
            row.addWidget(status)
            col.addLayout(row)
        action.setDefaultWidget(panel)
        menu.addAction(action)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.focus_track.mapToGlobal(self.focus_track.rect().bottomLeft()))

    def _show_summary(self):
        s = self.db.get_lamp_stats(self.selected_date)
        totals = self.db.get_focus_summary(self.selected_date)
        menu = QMenu(self)
        menu.addSection("累计打卡")
        menu.addAction(f"主打卡 {s['base_checkins']} 天 · 充能 {s['total_micro']} 次").setEnabled(False)
        menu.addAction(f"点亮 {s['total_lamps']} 盏 · 充能奖励 {s['bonus_lamps']} 盏").setEnabled(False)
        menu.addSection("专注时长")
        for name, key in [("当日", "today_minutes"), ("本周", "week_minutes"), ("累计", "total_minutes")]:
            menu.addAction(f"{name}   {format_duration(totals[key])}").setEnabled(False)
        menu.exec(self.summary_btn.mapToGlobal(self.summary_btn.rect().topLeft()))
        menu.deleteLater()

    def _toolbar(self):
        self.bar = QWidget()
        self.bar.setFixedHeight(60)
        self.bar.installEventFilter(self)
        row = box(self.bar, (0, 0, 0, 5), 6)
        self.toggle = button(
            "", "sidebar.left", "显示或隐藏侧栏  ⌃⌘S", self.toggle_sidebar, size=19, height=32
        )
        row.addWidget(self.toggle)
        row.addSpacing(6)
        self.lbl_date_title = label("", "Day")
        self.lbl_date_badge = label("", "Weekday")
        row.addWidget(self.lbl_date_title)
        row.addWidget(self.lbl_date_badge)
        row.addStretch(2)
        self.lbl_status_hint = label("已自动保存")
        self.lbl_status_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_status_hint.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_status_hint.setMinimumWidth(0)
        self.lbl_status_hint.installEventFilter(self)
        row.addWidget(self.lbl_status_hint, 2)
        row.addSpacing(7)
        nav = QFrame()
        nav.setObjectName("Segments")
        nav.setFixedHeight(30)
        navrow = box(nav, (2, 1, 2, 1), 0)
        for title, glyph, tip, fn in [
            ("", "chevron.left", "前一天  ⌘[", lambda: self._change_selected_date(-1)),
            ("今天", "", "回到今天  ⌘T", self._go_to_today),
            ("", "chevron.right", "后一天  ⌘]", lambda: self._change_selected_date(1)),
        ]:
            navrow.addWidget(button(title, glyph, tip, fn, "Small" if glyph else "DayNav", 13, height=26))
        row.addWidget(nav)
        row.addSpacing(5)
        self.btn_cloud_sync = button("云同步", "icloud", "云同步", self._open_cloud_sync_dialog, "Cloud", 18)
        row.addWidget(self.btn_cloud_sync)
        row.addWidget(button("", "doc.on.doc", "复制当日  ⇧⌘C", self._copy_current_day, size=17))
        self.export_btn = button(
            "导出", "square.and.arrow.up", "导出全部记录为 TXT", self._export_all_txt, style="Export", size=17
        )
        row.addWidget(self.export_btn)
        self.options = button("设置", "gearshape", "设置", style="Options", size=17)
        options = QMenu(self.options)
        options.addAction("管理习惯…", self._open_habit_dialog)
        options.addAction("云同步设置…", self._open_cloud_sync_dialog)
        options.addAction("显示或隐藏侧栏", self.toggle_sidebar)
        self.options.clicked.connect(
            lambda: options.popup(self.options.mapToGlobal(self.options.rect().bottomLeft()))
        )
        row.addWidget(self.options)
        self.body.addWidget(self.bar)
        self.history_banner = QFrame()
        self.history_banner.setObjectName("HistoryBanner")
        banner = box(self.history_banner, (12, 3, 8, 3), 6)
        self.history_banner_text = label("", "History")
        self.btn_back_today = button("返回今天", action=self._go_to_today, style="GhostLink")
        banner.addWidget(self.history_banner_text, 1)
        banner.addWidget(self.btn_back_today)
        self.body.addWidget(self.history_banner)
        self.body.addSpacing(6)

    def eventFilter(self, obj, event):
        if obj is getattr(self, "lbl_status_hint", None) and event.type() == QEvent.Type.Resize:
            if obj.toolTip() and obj.text() not in ("已自动保存", "正在输入..."):
                obj.setText(
                    obj.fontMetrics().elidedText(
                        obj.toolTip(), Qt.TextElideMode.ElideRight, max(0, obj.width() - 3)
                    )
                )
        if obj is getattr(self, "hero", None) and event.type() == QEvent.Type.Resize:
            self._fit_habit()
        if obj is getattr(self, "bar", None):
            if event.type() == QEvent.Type.MouseButtonDblClick:
                self.showNormal() if self.isMaximized() else self.showMaximized()
                return True
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                return self.windowHandle().startSystemMove()
        return super().eventFilter(obj, event)

    def _habit(self):
        self.hero = QWidget()
        self.tiles = box(self.hero, gap=16)
        self.habit_panel = HabitCard()
        self.pomodoro = PomodoroCard(self.settings)
        self.pomodoro.focus_finished.connect(self._credit_session)
        self.pomodoro.notice.connect(self._flash_status)
        self.charge_panel = HabitCard()
        for card, weight in [(self.habit_panel, 39), (self.pomodoro, 27), (self.charge_panel, 34)]:
            card.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            self.tiles.addWidget(card, weight)
        self.hero.setFixedHeight(166)
        self.hero.setMinimumWidth(0)
        self.hero.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.hero.installEventFilter(self)
        row = box(self.habit_panel, (12, 10, 12, 10), 12)
        self.lamp_grid = ProgressRing()
        self.lamp_grid.clicked.connect(self._on_lamp_clicked)
        row.addWidget(self.lamp_grid)
        habit = self.habit_info = box(vertical=True)
        habit.addStretch()
        self.habit_header = box(gap=4)
        self.lbl_habit_title = label("", "Habit")
        self.lbl_habit_title.setMinimumWidth(0)
        self.habit_header.addWidget(self.lbl_habit_title)
        self.habit_header.addWidget(
            button("", "pencil", "修改习惯名称或更换习惯", self._open_habit_dialog, "Small", 15, "quiet", 24)
        )
        self.habit_header.addStretch()
        self.badge = QFrame()
        self.badge.setObjectName("RoundBadge")
        self.badge.setFixedHeight(24)
        self.lamp_grid.round.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box(self.badge, (10, 0, 10, 0)).addWidget(self.lamp_grid.round)
        self.habit_header.addWidget(self.badge)
        self.badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        habit.addLayout(self.habit_header)
        self.day_row = box(gap=5)
        self.day_prefix = label("累计打卡", "Metric")
        self.day_unit = label("天", "Metric")
        self.days = RollingLabel(16, QFont.Weight.DemiBold, "DayNumber")
        for child in (self.day_prefix, self.days, self.day_unit):
            self.day_row.addWidget(child)
        self.day_row.addStretch()
        habit.addLayout(self.day_row)
        self.achievements = QWidget()
        pair = box(self.achievements, gap=5)
        self.sun_count = RollingLabel(14, QFont.Weight.DemiBold, "AwardValue")
        self.moon_count = RollingLabel(14, QFont.Weight.DemiBold, "AwardValue")
        self.award_names = []
        for name, glyph, tint, counter in [
            ("太阳", "sun.max.fill", AMBER, self.sun_count),
            ("月亮", "moon.fill", "#8a9fb6", self.moon_count),
        ]:
            if self.award_names:
                divider = QFrame()
                divider.setObjectName("HabitDivider")
                divider.setFixedSize(1, 14)
                pair.addSpacing(5)
                pair.addWidget(divider)
                pair.addSpacing(5)
            icon = label()
            icon.glyph = (glyph, tint)
            icon.setFixedSize(19, 19)
            pair.addWidget(icon)
            caption = label(name, "AwardName")
            self.award_names.append(caption)
            pair.addWidget(caption)
            pair.addWidget(counter)
        pair.addStretch()
        habit.addWidget(self.achievements)
        self.btn_checkin = CheckButton()
        self.btn_checkin.clicked.connect(self.toggle_checkin_for_selected_date)
        habit.addWidget(self.btn_checkin)
        habit.addStretch()
        row.addLayout(habit, 1)

        charge = box(self.charge_panel, (18, 12, 18, 12), vertical=True)
        charge.addStretch()
        header = box(gap=4)
        icon = label()
        icon.glyph = ("bolt", "#546276")
        icon.setFixedSize(16, 16)
        header.addWidget(icon)
        header.addWidget(label("充能", "PaneTitle"))
        header.addStretch()
        self.btn_micro_list = button(
            " ", tip="查看充能明细", action=self._open_micro_list_dialog, style="ChargeDetail", height=25
        )
        history = box(self.btn_micro_list, (7, 0, 6, 0), 4)
        self.daily_charge = RollingLabel(12)
        history.addWidget(self.daily_charge)
        chevron = label()
        chevron.glyph = ("chevron.right", "#93949f")
        chevron.setFixedSize(10, 10)
        chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        history.addWidget(chevron)
        header.addWidget(self.btn_micro_list)
        self.btn_micro_undo = button(
            "", "arrow.uturn.backward", "撤销最近一次充能", self._undo_micro_checkin, "Small", 14, "quiet", 24
        )
        header.addWidget(self.btn_micro_undo)
        charge.addLayout(header)
        charge.addSpacing(14)
        progress = box(gap=10)
        self.charge_meter = ChargeMeter()
        progress.addWidget(self.charge_meter, 1)
        self.remainder = RollingLabel()
        progress.addWidget(self.remainder)
        charge.addLayout(progress)
        charge.addSpacing(18)
        controls = box(gap=8)
        self.input_micro_note = QLineEdit()
        self.input_micro_note.setFixedHeight(34)
        self.input_micro_note.setMinimumWidth(80)
        self.input_micro_note.setPlaceholderText("充能备注（可选）")
        self.input_micro_note.setObjectName("ChargeNote")
        self.input_micro_note.returnPressed.connect(self._add_micro_checkin)
        controls.addWidget(self.input_micro_note, 1)
        self.btn_micro_plus = button(
            "充能", "plus", "每累计充能 5 次奖励一盏灯", self._add_micro_checkin, "Charge", 14, "charge", 34
        )
        self.btn_micro_plus.setFixedWidth(80)
        for button_widget in (self.btn_micro_list, self.btn_micro_plus, self.btn_micro_undo):
            button_widget.setCursor(Qt.CursorShape.PointingHandCursor)
        controls.addWidget(self.btn_micro_plus)
        charge.addLayout(controls)
        charge.addStretch()
        self.body.addWidget(self.hero)

    def _fit_habit(self):
        width = self.hero.width()
        small = width < 800
        self.tiles.setSpacing(8 if small else 16)
        margin = 8 if small else 16
        self.charge_panel.layout().setContentsMargins(margin, 8, margin, 8)
        card = round((width - 2 * self.tiles.spacing()) * 0.39)
        wide = card >= 435
        pad = 9 if card < 300 else 16 if not wide else 24
        gap = 8 if card < 300 else 14 if not wide else 28
        self.habit_panel.layout().setContentsMargins(pad, 6, pad, 6)
        self.habit_panel.layout().setSpacing(gap)
        size = min(
            self.hero.height() - 22,
            max(90, round(card * 0.40)),
            card - 2 * pad - gap - (171 if card >= 330 else 106),
        )
        self.lamp_grid.setFixedSize(size, size)
        self.info_width = card - 2 * pad - gap - size
        self.habit_info.setSpacing(3 if self.hero.height() < 165 else 9 if not wide else 12)
        for caption in self.award_names:
            caption.setVisible(self.info_width >= 142)
        self.pomodoro.fit(small, self.hero.height() < 165)
        self.btn_checkin.setFixedHeight(30 if self.hero.height() < 165 else 35 if not wide else 40)
        self.btn_checkin.setFont(system_font(13 if not wide else 15, QFont.Weight.DemiBold))
        for item in (self.day_prefix, self.day_unit):
            item.setFont(system_font(12 if card < 300 else 14))
        self.days.setFont(system_font(14 if card < 300 else 16, QFont.Weight.DemiBold, tabular=True))
        self.btn_micro_plus.setFixedWidth(68 if small else 80)
        self.input_micro_note.setPlaceholderText("备注（可选）" if small else "充能备注（可选）")
        self.export_btn.setText("" if small else "导出")
        self.options.setText("" if small else "设置")
        self.lbl_habit_title.setFont(
            system_font(16 if card < 300 else 18 if not wide else 20, QFont.Weight.DemiBold)
        )
        self._fit_title()

    def _fit_title(self):
        width = self.hero.width()
        small = width < 800
        widget = self.lbl_habit_title
        width_right = getattr(self, "info_width", 180)
        available = width_right - 32
        badge_width = self.badge.sizeHint().width() + 6
        inline = widget.fontMetrics().horizontalAdvance(widget.toolTip()) + badge_width <= available
        layout = self.habit_header if inline else self.day_row
        if width_right < 170 and not inline:
            layout = self.habit_info
        if layout.indexOf(self.badge) < 0:
            if layout is self.habit_info:
                layout.insertWidget(2, self.badge, 0, Qt.AlignmentFlag.AlignLeft)
            else:
                layout.addWidget(self.badge)
        if inline:
            available -= badge_width
        self.day_prefix.setText(
            "累计" if width_right < 140 or (layout is self.day_row and width_right < 194) else "累计打卡"
        )
        widget.setText(
            widget.fontMetrics().elidedText(widget.toolTip(), Qt.TextElideMode.ElideRight, max(45, available))
        )
        remaining = 30 - self.lamp_grid._current
        self.achievements.setToolTip(f"每 10 盏获得一个月亮，3 个月亮兑换一颗太阳。再点亮 {remaining} 盏灯，获得下一颗太阳。")

    def _editors(self):
        self.columns_split = QSplitter(Qt.Orientation.Horizontal)
        self.right_split = QSplitter(Qt.Orientation.Vertical)
        for split in self._view_splits().values():
            split.setHandleWidth(15)
            split.setChildrenCollapsible(False)
        self.body.addSpacing(15)
        self.body.addWidget(self.columns_split, 1)
        self.board = PlanBoard(self)
        self.panes = {}
        for key, title, glyph in (("work", "工作计划", "briefcase"),
                                  ("life", "生活计划", "leaf"),
                                  ("summary", "小结与复盘", "square.and.pencil")):
            pane = self._pane(title, glyph, key)
            self.panes[key] = pane
            if key == "work":
                self.columns_split.addWidget(pane)
            else:
                self.right_split.addWidget(pane)
        self.columns_split.addWidget(self.right_split)
        self.columns_split.setSizes([590, 410])
        self.right_split.setSizes([470, 530])

    def _view_splits(self):
        return {"plansColumns": self.columns_split, "lifeSummary": self.right_split}

    def _load_plans(self, rec):
        self.board.load(rec)

    def _write_plans(self, rec):
        self.board.snapshot(rec)

    def focus_quick(self):
        if self._focused_pane in ("life", "summary"):
            self._leave_focus()
        self.board.quick.setFocus()

    def _pane(self, title, glyph, key):
        pane = HabitCard()
        pane.setMinimumSize(260 if key == "work" else 194, 155 if key == "work" else 114)
        pane.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        col = box(pane, (19, 13, 16, 15), 9, True)
        header = box(gap=7)
        sig = label()
        sig.glyph = (glyph, color("#506075", "#c3c9d2"))
        sig.setFixedSize(20, 20)
        header.addWidget(sig)
        header.addWidget(label(title, "PaneTitle"))
        header.addStretch()
        expand = button(
            "",
            "arrow.up.left.and.arrow.down.right",
            "放大" + title,
            lambda: self._toggle_focus_writing(key),
            "Expand",
            14,
            "quiet",
            26,
        )
        self.focus_write_buttons[key] = expand
        header.addWidget(expand)
        col.addLayout(header)
        if key == "summary":
            editor = self.txt_summary = QTextEdit()
            editor.setObjectName("PaperEditor")
            editor.setFont(system_font(14))
            editor.setAccessibleName(title)
            editor.setAcceptRichText(False)
            editor.setTabChangesFocus(True)
            editor.setPlaceholderText("今天有哪些收获？")
            editor.setMinimumSize(130, 44)
            editor.document().setDocumentMargin(1)
            editor.textChanged.connect(self._schedule_autosave)
            editor.textChanged.connect(self._ensure_summary_line_spacing)
            col.addWidget(editor, 1)
        else:
            col.addWidget(self.board.columns[key], 1)
            if key == "work":
                col.addWidget(self.board.footer)
        return pane

    def _spawn_charge_effect(self, widget, label="+1 ⚡", milestone=False):
        # The ring and charge segments provide feedback directly at the changed value.
        return

    def _refresh_lamp_ui(self, animate=False):
        s = self.db.get_lamp_stats(self.selected_date)
        same_day = getattr(self, "_habit_date", None) == self.selected_date
        self._habit_date = self.selected_date
        animate = self.hero.isVisible() and same_day and self.lbl_habit_title.toolTip() == s["habit_name"]
        self.lbl_habit_title.setToolTip(s["habit_name"])
        lamp_change = s["total_lamps"] - (self.lamp_grid.total or 0)
        self.lamp_grid.display(s, animate)
        self._fit_title()
        self.days.set_value(s["base_checkins"], animate=animate)
        self.sun_count.set_value(s["sun_count"], animate=animate)
        self.moon_count.set_value(s["current_moons"], change=lamp_change, animate=animate)
        today = self.selected_date == self.today_key
        self.btn_checkin.display(s["is_checked_on_date"], today, animate)
        n = s["date_micro_count"]
        self.daily_charge.set_value(n, f"{'今日' if today else '当日'} {n} 次", animate=animate)
        self.btn_micro_list.setFixedWidth(self.daily_charge.sizeHint().width() + 31)
        self.btn_micro_list.setAccessibleName(f"{self.daily_charge.text()}，查看充能明细")
        self.btn_micro_undo.setEnabled(n > 0)
        total = s["total_micro"]
        change = total - (self.charge_meter.total or 0)
        remainder = s["micro_remainder"]
        self.remainder.set_value(remainder, f"{remainder} / 5", change=change, animate=animate)
        self.charge_meter.set_total(total, animate)
        self.charge_meter.setAccessibleName(f"充能进度 {remainder} / 5，再充能 {5 - remainder} 次点亮一盏灯")

    def _credit_session(self, day, minutes):
        # Timers follow the actual completion date even while browsing the calendar.
        previous = self.db.get_record(day)["focus_minutes"]
        self._set_focus_minutes(previous + minutes, day=day)

    def _refresh_focus_ui(self, rec):
        mins = rec["focus_minutes"]
        tier = get_focus_level_info(mins)
        totals = self.db.get_focus_summary(self.selected_date)
        key = {"day": "today_minutes", "week": "week_minutes", "total": "total_minutes"}[self.focus_period]
        self.lbl_focus_summary.set_value(totals[key], format_duration(totals[key]))
        length = len(self.lbl_focus_summary.text())
        points = 17 if length > 9 else 20 if length >= 7 else 26
        self.lbl_focus_summary.setFont(system_font(points, QFont.Weight.Medium, tabular=True))
        self.lbl_focus_summary.setToolTip(
            f"当日 {format_duration(mins)} · 本周 {format_duration(totals['week_minutes'])} · 累计 {format_duration(totals['total_minutes'])}"
        )
        self.focus_period_buttons[self.focus_period].setChecked(True)
        if self.focus_level != tier["level"]:
            self.focus_level = tier["level"]
            self._color_focus_level()
        name = f"{tier['name']}  Lv.{self.focus_level}"
        self.lbl_focus_level.setText(name + "  ›")
        self.lbl_focus_level.setAccessibleName(f"当日{name}，查看全部专注等级")
        self.lbl_focus_next.setText(
            f"当日再专注 {tier['remaining_minutes']} 分钟解锁「{tier['next_name']}」"
            if tier["next_level"]
            else "已解锁全部宇宙等级"
        )
        self.focus_progress.setValue(tier["progress_pct"])
        self.focus_track.set_minutes(mins, self.focus_level)
        self.btn_focus_undo.setVisible(
            bool(self.last_focus_change and self.last_focus_change[0] == self.selected_date)
        )

    def load_date_view(self, date_key):
        super().load_date_view(date_key)
        day = QDate.fromString(date_key, "yyyy-MM-dd")
        title = day.toString("M月d日" if date_key[:4] == self.today_key[:4] else "yyyy年M月d日")
        self.lbl_date_title.setText(title)
        self.lbl_date_badge.setStyleSheet("")
        self.lbl_date_badge.setText("星期" + WEEKDAYS[day.dayOfWeek() - 1][-1])
        self.history_banner_text.setText(
            ("历史记录" if date_key < self.today_key else "未来计划") + "   ·   更改将保存至 " + date_key
        )
        self.bar.layout().setContentsMargins(92 if self.expanded and self.rail.isHidden() else 0, 0, 0, 5)

    def _flash_status(self, message):
        super()._flash_status(message)
        self.lbl_status_hint.setToolTip(message)
        self.lbl_status_hint.setText(
            self.lbl_status_hint.fontMetrics().elidedText(
                message, Qt.TextElideMode.ElideRight, self.lbl_status_hint.width()
            )
        )

    def _refresh_backlog_ui(self):
        super()._refresh_backlog_ui()
        first = self.backlog_list_layout.itemAt(0)
        if first and isinstance(first.widget(), QLabel):
            empty = first.widget()
            empty.setText("暂无待办")
            empty.setStyleSheet("")
            empty.setObjectName("MutedHint")
            empty.setContentsMargins(0, 9, 0, 0)

    def _make_backlog_row(self, item):
        row = super()._make_backlog_row(item)
        text = row.findChild(QLabel)
        text.setTextFormat(Qt.TextFormat.PlainText)
        text.setStyleSheet("")
        text.setObjectName("MutedHint" if item["done"] else "Todo")
        font = system_font(12 if item["done"] else 13)
        font.setStrikeOut(bool(item["done"]))
        text.setFont(font)
        # Align the checkbox to the first line, also when the task wraps.
        checkbox = row.findChild(QCheckBox)
        checkbox.setStyleSheet("")
        checkbox.setFixedHeight(22)
        row.layout().setSpacing(10)
        return row

    def _leave_focus(self):
        if self._focused_pane:
            self._toggle_focus_writing(self._focused_pane)

    def _toggle_focus_writing(self, key):
        splits = self._view_splits()
        if self._focused_pane == key:
            self._focused_pane = None
            self.hero.show()
            for pane in self.panes.values():
                pane.show()
            for name, split in splits.items():
                split.show()
                split.restoreState(self._pre_focus_states[name])
            self._pre_focus_states = None
        else:
            if not self._focused_pane:
                self._pre_focus_states = {k: s.saveState() for k, s in splits.items()}
            self._focused_pane = key
            self.hero.hide()
            self.right_split.setVisible(key != "work")
            for name, pane in self.panes.items():
                pane.setVisible(name == key)
            if key == "summary":
                self.txt_summary.setFocus()
            elif key == "work":
                self.focus_quick()
            else:
                self.board.columns[key].focus_new()
        for name, b in self.focus_write_buttons.items():
            active = self._focused_pane == name
            mark(
                b,
                "arrow.down.right.and.arrow.up.left" if active else "arrow.up.left.and.arrow.down.right",
                14,
                "quiet",
            )
            b.setToolTip("还原编辑区  Esc" if active else "放大编辑区")
            b.setAccessibleName(b.toolTip())

    def toggle_sidebar(self):
        self._sidebar_pref = self.rail.isHidden()
        self._fit_sidebar()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "bar"):
            self._compact()

    def _compact(self):
        compact = self.height() < 725
        self.calendar.setFixedHeight(168 if compact else 187)
        self.rail.layout().setContentsMargins(17, 38 if self.expanded else 14, 17, 8)
        self.hero.setFixedHeight(148 if compact else 192)
        self.summary_btn.setVisible(True)
        self.bar.setFixedHeight(51 if compact else 62)

    def _fit_sidebar(self):
        show = self._sidebar_pref and self.width() >= 914
        self.rail.setVisible(show)
        self.bar.layout().setContentsMargins(92 if self.expanded and not show else 0, 0, 0, 5)

    def save_view_state(self):
        self.settings.beginGroup("macLayout")
        try:
            self.settings.setValue("sidebar", self._sidebar_pref)
            super().save_view_state()
        finally:
            self.settings.endGroup()

    def _restore_view_state(self):
        self.settings.beginGroup("macLayout")
        try:
            self._sidebar_pref = self.settings.value("sidebar", True, type=bool)
            if not self.settings.contains("geometry"):
                screen = QApplication.primaryScreen().availableGeometry()
                self.resize(min(1220, screen.width() - 64), min(800, screen.height() - 64))
                self.move(screen.center() - self.rect().center())
            super()._restore_view_state()
        finally:
            self.settings.endGroup()
        self._fit_sidebar()
