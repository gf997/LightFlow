"""Day-scoped plan rows, nested progress timelines and keyboard capture."""
from datetime import datetime, timezone
from uuid import uuid4

from PySide6.QtCore import QEvent, QPoint, QTimer, Qt, Signal, QPropertyAnimation
from PySide6.QtWidgets import (
    QCheckBox, QGridLayout, QFrame, QGraphicsOpacityEffect, QLineEdit,
    QMenu, QMessageBox, QScrollArea, QSizePolicy, QTextEdit, QWidget,
)

from mac_style import box, button, mark, system_font
from numbered_text_edit import TimestampEditDialog
from text_format import progress_entries_to_text

KINDS = ("work", "life")
TITLES = {"work": "工作计划", "life": "生活计划"}
OTHER = "其他进展"


def repaint_style(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class InlineText(QTextEdit):
    """A wrapping, directly editable row. The surrounding card owns the scrollbar."""
    next_line = Signal()
    add_log = Signal()

    def __init__(self, value, title=False):
        super().__init__()
        self.title = title
        self.setObjectName("PlanText" if title else "LogText")
        self.setAccessibleName("计划标题" if title else "进展内容")
        self.setFont(system_font(14 if title else 13))
        self.setAcceptRichText(False)
        self.setTabChangesFocus(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.document().setDocumentMargin(0)
        self.setPlainText(value)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)
        self.fit()

    def fit(self):
        height = int(self.document().size().height() + 0.99)
        self.setFixedHeight(max(self.fontMetrics().height(), height) + 5)

    def wheelEvent(self, event):
        event.ignore()

    def event(self, event):
        if (event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Tab
                and self.title and self.textCursor().atEnd() and self.toPlainText().strip()):
            self.add_log.emit()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.title and event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.add_log.emit()
            else:
                self.next_line.emit()
            return
        super().keyPressEvent(event)


class HoverRow(QFrame):
    def __init__(self):
        super().__init__()
        self.tools = QWidget()
        self.buttons = box(self.tools, gap=1)
        self.opacity = QGraphicsOpacityEffect(self.tools)
        self.tools.setGraphicsEffect(self.opacity)
        self.fade = QPropertyAnimation(self.opacity, b"opacity", self)
        self.fade.setDuration(120)
        self.opacity.setOpacity(0)

    def reveal(self, visible):
        self.fade.stop()
        self.fade.setEndValue(1.0 if visible else 0.0)
        self.fade.start()

    def enterEvent(self, event):
        self.reveal(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.reveal(False)
        super().leaveEvent(event)


def tool(glyph, tip, callback):
    b = button("", glyph, tip, callback, "PlanTool", 13, "quiet", 23)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b


class LogRow(HoverRow):
    def __init__(self, group, entry):
        super().__init__()
        self.group, self.entry = group, entry
        row = box(self, (8, 0, 1, 0), 6)
        self.stamp = button(entry["time"] or "—", tip="修改时间", action=self.change_time,
                            style="LogTime", height=23)
        self.stamp.setFont(system_font(12, tabular=True))
        self.stamp.setFixedWidth(43)
        self.stamp.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.stamp, 0, Qt.AlignmentFlag.AlignTop)
        self.key = "content" if group.task else "text"
        self.editor = InlineText(entry[self.key])
        self.editor.textChanged.connect(self.edit)
        self.editor.next_line.connect(self.editor.clearFocus)
        row.addWidget(self.editor, 1)
        self.buttons.addWidget(tool("xmark", "删除这条进展", self.remove))
        row.addWidget(self.tools, 0, Qt.AlignmentFlag.AlignTop)

    def edit(self):
        self.entry[self.key] = self.editor.toPlainText()
        self.group.board.changed()

    def change_time(self):
        dialog = TimestampEditDialog(self.entry["time"], self.entry[self.key], self)
        if dialog.exec() and self.group.live():
            self.entry["time"] = dialog.value()
            self.stamp.setText(self.entry["time"])
            self.group.board.changed()
        dialog.deleteLater()

    def remove(self):
        if not self.group.live():
            return
        self.group.logs.remove(self.entry)
        self.group.timeline.layout().removeWidget(self)
        self.hide()
        self.deleteLater()
        self.group.update_count()
        self.group.board.commit()


class TaskGroup(QWidget):
    def __init__(self, board, kind, task):
        super().__init__()
        self.board, self.kind, self.task = board, kind, task
        self.key = task["id"] if task else ""
        self.logs = task["logs"] if task else board.other
        self.collapsed = False
        column = box(self, gap=3, vertical=True)
        self.header = HoverRow()
        self.header.setObjectName("PlanHeader")
        row = QGridLayout(self.header)
        row.setContentsMargins(4, 2, 2, 2)
        row.setHorizontalSpacing(6)
        row.setVerticalSpacing(1)
        row.setColumnStretch(1, 1)
        self.compact = False
        self.count = button(" ", action=self.fold, style="LogCount", height=21)
        self.count.setCursor(Qt.CursorShape.PointingHandCursor)
        if task:
            self.check = QCheckBox()
            self.check.setAccessibleName("标记计划完成")
            self.check.setChecked(bool(task.get("done")))
            self.check.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)
            self.check.setFixedSize(17, 26)
            self.check.toggled.connect(self.set_done)
            row.addWidget(self.check, 0, 0, Qt.AlignmentFlag.AlignTop)
            self.title = InlineText(task["text"], True)
            self.title.textChanged.connect(self.edit_title)
            self.title.add_log.connect(self.open_input)
            self.title.next_line.connect(board.columns[kind].focus_new)
            row.addWidget(self.title, 0, 1)
            self.style_title()
            row.addWidget(self.count, 0, 2)
            self.plus = tool("plus", "添加进展  Tab / ⇧↩", self.open_input)
            self.pin = tool("scope", "设为当前专注", self.set_current)
            self.header.buttons.addWidget(self.plus)
            self.header.buttons.addWidget(self.pin)
            self.header.buttons.addWidget(tool("trash", "删除计划，保留进展", self.delete_task))
            row.addWidget(self.header.tools, 0, 3)
        else:
            row.addWidget(self.count, 0, 0)
        column.addWidget(self.header)
        branch = box(gap=0, vertical=True)
        branch.setContentsMargins(12, 0, 0, 1)
        self.timeline = QFrame()
        self.timeline.setObjectName("Timeline")
        box(self.timeline, gap=1, vertical=True)
        for log in self.logs:
            if str(log.get("content" if task else "text", "")).strip():
                self.add_row(log)
        branch.addWidget(self.timeline)
        self.input = QLineEdit()
        self.input.setObjectName("InlineLog")
        self.input.setPlaceholderText("记录进展，回车保存")
        self.input.setAccessibleName("添加进展")
        self.input.setMaxLength(1000000)
        self.input.setVisible(False)
        self.input.returnPressed.connect(self.submit)
        self.input.installEventFilter(self)
        branch.addWidget(self.input)
        column.addLayout(branch)
        self.update_count()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 315
        if self.task and compact != self.compact:
            self.compact = compact
            grid = self.header.layout()
            grid.removeWidget(self.count)
            if compact:
                grid.addWidget(self.count, 1, 1, 1, 3, Qt.AlignmentFlag.AlignLeft)
            else:
                grid.addWidget(self.count, 0, 2)

    def live(self):
        return self.board.groups.get(self.key) is self

    def add_row(self, entry):
        widget = LogRow(self, entry)
        self.timeline.layout().addWidget(widget)
        return widget

    def update_count(self):
        n = self.timeline.layout().count()
        self.count.setVisible(n > 3 if self.task else True)
        if not self.task:
            self.setVisible(n > 0)
        if self.task and n <= 3:
            self.collapsed = False
        self.timeline.setVisible(bool(n) and not self.collapsed)
        prefix = "" if self.task else OTHER + "  "
        self.count.setText(prefix + str(n) + (" 条进展" if self.task else " 条"))
        self.count.setToolTip("展开进展" if self.collapsed else "收起进展")
        mark(self.count, "chevron.right" if self.collapsed else "chevron.down", 9, "quiet")

    def fold(self):
        self.collapsed = not self.collapsed
        self.update_count()

    def style_title(self):
        done = self.check.isChecked()
        font = system_font(14)
        font.setStrikeOut(done)
        self.title.setFont(font)
        self.title.setProperty("done", done)
        repaint_style(self.title)

    def set_done(self, checked):
        self.task["done"] = checked
        self.style_title()
        if checked and self.key == self.board.current:
            self.board.set_current("")
        self.board.commit()

    def edit_title(self):
        self.task["text"] = self.title.toPlainText()
        self.board.refresh_target()
        self.board.changed()

    def set_current(self):
        self.board.set_current("" if self.board.current == self.key else self.key)

    def highlight(self, active):
        self.header.setProperty("active", active)
        repaint_style(self.header)
        if self.header.isVisible():
            self.header.reveal(self.header.underMouse())
        mark(self.pin, "scope", 14, "charge" if active else "quiet")
        self.pin.setToolTip("取消当前专注" if active else "设为当前专注")

    def delete_task(self):
        answer = QMessageBox.question(self, "删除计划", "删除这条计划？已有进展将保留在「其他进展」中。",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes and self.live():
            self.board.remove(self)

    def open_input(self):
        if self.live():
            self.collapsed = False
            self.update_count()
            self.input.show()
            self.input.setFocus()
            self.board.reveal(self, self.input)

    def eventFilter(self, obj, event):
        if obj is self.input:
            if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
                self.input.clear()
                self.input.hide()
                if self.task:
                    self.title.setFocus()
                return True
            if event.type() == QEvent.Type.FocusOut and not self.input.text():
                self.input.hide()
        return super().eventFilter(obj, event)

    def submit(self):
        if self.live() and self.board.append(self.key, self.input.text()):
            self.input.clear()
            self.input.hide()
            if self.task:
                self.title.setFocus()


class PlanColumn(QScrollArea):
    def __init__(self, board, kind):
        super().__init__()
        self.board, self.kind = board, kind
        self.setObjectName("PlanList")
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMinimumSize(100, 44)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        host = QWidget()
        self.rows = box(host, (0, 0, 3, 2), 6, True)
        self.rows.setSizeConstraint(self.rows.SizeConstraint.SetMinimumSize)
        self.setWidget(host)
        self.add = QLineEdit()
        self.add.setObjectName("NewPlan")
        self.add.setFont(system_font(14))
        self.add.setPlaceholderText("＋  添加" + TITLES[kind])
        self.add.setAccessibleName("添加" + TITLES[kind])
        self.add.setMaxLength(1000000)
        self.add.textEdited.connect(self.draft)
        self.add.returnPressed.connect(self.submit)
        self.add.editingFinished.connect(self.finish_pending)
        self.add.installEventFilter(self)
        self.pending = None
        self.rows.addWidget(self.add)
        self.rows.addStretch()

    def focus_new(self):
        self.add.setFocus()
        self.ensureWidgetVisible(self.add)

    def eventFilter(self, obj, event):
        if obj is getattr(self, "add", None) and event.type() == QEvent.Type.KeyPress and self.add.text().strip():
            if event.key() == Qt.Key.Key_Tab or (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                                                 and event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                self.submit(True)
                return True
        return super().eventFilter(obj, event)

    def draft(self, text):
        if text.strip():
            if self.pending is None:
                self.pending = {"id": uuid4().hex, "done": False, "logs": [],
                                **({"prio": "中"} if self.kind == "work" else {"tag": "生活"})}
            self.pending["text"] = text.strip()
        else:
            self.pending = None
        self.board.changed()

    def finish_pending(self):
        if (self.pending and not self.board.window._loading_ui
                and self.board.day == self.board.window.selected_date):
            self.submit(keep_focus=False)

    def submit(self, inline=False, keep_focus=True):
        if not self.add.text().strip():
            return
        self.draft(self.add.text())
        task = self.pending
        self.pending = None
        self.add.clear()
        self.board.plans[self.kind].append(task)
        group = self.board.insert(self.kind, task)
        self.board.commit()
        if inline:
            group.open_input()
        elif keep_focus:
            self.focus_new()
            self.board.reveal(group, self.add)


class QuickField(QLineEdit):
    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.parentWidget().setProperty("editing", True)
        repaint_style(self.parentWidget())

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.parentWidget().setProperty("editing", False)
        repaint_style(self.parentWidget())


class PlanBoard:
    def __init__(self, window):
        self.window = window
        self.changed = window._schedule_autosave
        self.commit = window._save_text_fields
        self.day = None
        self.plans = {kind: [] for kind in KINDS}
        self.other = []
        self.groups = {}
        self.columns = {kind: PlanColumn(self, kind) for kind in KINDS}
        self.drafts = {}
        self.current = self.recent = ""
        self.override = None
        self.footer = QFrame()
        self.footer.setObjectName("QuickLogBox")
        row = box(self.footer, (6, 4, 5, 4), 5)
        self.capsule = button(OTHER, "chevron.down", "选择进展归属", self.menu,
                              "TargetChip", 10, "quiet", 26)
        self.capsule.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.capsule.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.capsule)
        self.quick = QuickField()
        self.quick.setObjectName("QuickLog")
        self.quick.setPlaceholderText("记录进展，# 选择计划")
        self.quick.setAccessibleName("快速记录进展")
        self.quick.setMaxLength(1000000)
        self.quick.returnPressed.connect(self.submit)
        self.quick.textEdited.connect(self.suggest)
        self.quick.setMinimumWidth(35)
        row.addWidget(self.quick, 1)
        self.send = tool("arrow.up.circle.fill", "提交进展  ↩", self.submit)
        mark(self.send, "arrow.up.circle.fill", 19, "quiet")
        row.addWidget(self.send)
        self.popup = QMenu(self.footer)

    def insert(self, kind, task):
        group = TaskGroup(self, kind, task)
        self.groups[group.key] = group
        col = self.columns[kind]
        col.rows.insertWidget(col.rows.indexOf(col.add) if task else col.rows.count() - 1, group)
        return group

    def snapshot(self, record):
        for kind, col in self.columns.items():
            record[kind + "_plans"] = self.plans[kind] + ([col.pending] if col.pending else [])
        if record.get("progress_entries") != self.other:
            record["progress"] = progress_entries_to_text(self.other)
        record["progress_entries"] = self.other

    def load(self, rec):
        day = rec["date_key"]
        current = {}
        self.snapshot(current)
        if day == self.day and all(current[k] == rec[k] for k in ("work_plans","life_plans","progress_entries")):
            return
        if self.day:
            self.drafts[self.day] = (self.quick.text(), self.override,
                {k: g.input.text() for k, g in self.groups.items() if g.input.text()})
        self.popup.close()
        self.day = day
        self.current = self.window.settings.value("activePlan/" + day, "", type=str)
        self.recent = ""
        previous = ""
        for group in self.groups.values():
            group.hide()
            self.columns[group.kind].rows.removeWidget(group)
            group.deleteLater()
        self.groups.clear()
        for kind in KINDS:
            col = self.columns[kind]
            col.pending = None
            col.add.clear()
            col.verticalScrollBar().setValue(0)
            self.plans[kind] = rec[kind + "_plans"]
            for task in self.plans[kind]:
                self.insert(kind, task)
                for log in task["logs"]:
                    if log.get("createdAt", "") > previous:
                        previous = log["createdAt"]
                        self.recent = task["id"]
        self.other = rec["progress_entries"]
        self.insert("work", None)
        draft, self.override, inline = self.drafts.pop(day, ("", None, {}))
        self.quick.setText(draft)
        for key, value in inline.items():
            if key in self.groups:
                self.groups[key].input.setText(value)
                self.groups[key].input.show()
        if self.override not in self.groups:
            self.override = None
        self.set_current(self.current if self.current in self.groups else "", save=False)

    def set_current(self, key, save=True):
        self.current = key
        if save:
            self.override = None
            self.window.settings.setValue("activePlan/" + self.day, key)
        for group in self.groups.values():
            if group.task:
                group.highlight(group.key == key)
        self.refresh_target()

    def target(self):
        return self.override if self.override is not None else self.current or self.recent

    def refresh_target(self):
        group = self.groups.get(self.target())
        name = group.task["text"] if group and group.task else OTHER
        name = name.strip() or "未命名计划"
        self.capsule.setText(self.capsule.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, 104))
        self.capsule.setToolTip(name + " · 点击切换归属")
        self.capsule.setAccessibleName(name)

    def menu(self):
        self.popup.clear()
        for kind in KINDS:
            if self.plans[kind]:
                self.popup.addSection(TITLES[kind])
                for task in self.plans[kind]:
                    self._choice(task["id"], task["text"].strip() or "未命名计划")
        self.popup.addSeparator()
        self._choice("", OTHER)
        pos = self.footer.mapToGlobal(QPoint(0, -self.popup.sizeHint().height() - 4))
        self.popup.popup(pos)
        self.popup.setActiveAction(next(a for a in self.popup.actions() if not a.isSeparator()))

    def _choice(self, key, text):
        short = self.capsule.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 310)
        action = self.popup.addAction(short.replace("&", "&&"))
        action.setData(key)
        action.setCheckable(True)
        action.setChecked(key == self.target())
        action.triggered.connect(lambda checked=False: self.choose(key))

    def choose(self, key):
        self.override = key
        self.refresh_target()
        self.quick.setFocus()

    def suggest(self, text):
        i = self.quick.cursorPosition()
        # Qt offsets count UTF-16 code units, including surrogate pairs.
        if not i or ("#" not in text and "＃" not in text):
            return
        self.quick.setSelection(i - 1, 1)
        if self.quick.selectedText() in ("#", "＃"):
            self.quick.backspace()
            self.menu()
        else:
            self.quick.deselect()

    def submit(self):
        if self.append(self.target(), self.quick.text()):
            self.quick.clear()
            self.quick.setFocus()

    def append(self, key, text):
        text = text.strip()
        if not text or key not in self.groups:
            return False
        now = datetime.now().astimezone()
        created = now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        group = self.groups[key]
        log = {"id": uuid4().hex, "time": now.strftime("%H:%M"), "createdAt": created}
        if key:
            log["content"] = text
            self.recent = key
        else:
            log.update(text=text, added_at=created)
        group.logs.append(log)
        row = group.add_row(log)
        group.collapsed = False
        group.update_count()
        self.refresh_target()
        self.commit()
        self.reveal(group, row)
        return True

    def reveal(self, group, widget):
        if self.window._focused_pane and self.window._focused_pane != group.kind:
            self.window._leave_focus()
        def scroll():
            if group.live() and widget.isVisible() and self.columns[group.kind].isAncestorOf(widget):
                col = self.columns[group.kind]
                # For entries taller than a compact card, keep the newest line in view.
                bottom = widget.mapTo(col.widget(), widget.rect().bottomLeft()).y()
                col.ensureVisible(0, bottom, 0, 7)
        # Wait for wrapping editors and the scroll area to settle after layout.
        QTimer.singleShot(35, widget, scroll)

    def remove(self, group):
        if not group.live():
            return
        other = self.groups[""]
        for entry in group.logs:
            log = dict(entry)
            log["text"] = log.pop("content")
            if log.get("createdAt"):
                log["added_at"] = log["createdAt"]
            self.other.append(log)
            other.add_row(log)
        other.update_count()
        self.plans[group.kind].remove(group.task)
        del self.groups[group.key]
        self.columns[group.kind].rows.removeWidget(group)
        group.hide()
        group.deleteLater()
        if self.override == group.key:
            self.override = None
        if self.recent == group.key:
            self.recent = ""
        if self.current == group.key:
            self.set_current("")
        else:
            self.refresh_target()
        self.commit()
