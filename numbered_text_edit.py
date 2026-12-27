# -*- coding: utf-8 -*-
"""极简纸感边距编辑器：支持自动序号（计划栏）与书写时间标记（工作进展栏）。"""
import re
import uuid
from datetime import datetime
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPalette, QFont, QPainter, QTextBlock, QTextBlockFormat, QTextBlockUserData, QTextCursor, QTextOption
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from styles import EDITOR_LINE_SPACING_PCT, IS_MACOS, LATIN_FONT_NAME


def normalize_time_text(raw: str) -> Optional[str]:
    """将用户输入的时间字符串规范化为 HH:MM；空串返回 ''，无效返回 None。"""
    cleaned = raw.strip().replace("：", ":").replace(".", ":")
    if not cleaned:
        return ""
    match = re.fullmatch(r"(\d{1,2}):(\d{1,2})", cleaned)
    if not match:
        digits = re.fullmatch(r"(\d{3,4})", cleaned)
        if not digits:
            return None
        token = digits.group(1)
        hour_s, min_s = (token[:1], token[1:]) if len(token) == 3 else (token[:2], token[2:])
    else:
        hour_s, min_s = match.groups()
    hour, minute = int(hour_s), int(min_s)
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return None


class TimestampBlockData(QTextBlockUserData):
    def __init__(self, time_str: str = "", entry_id: str = ""):
        super().__init__()
        self.time_str = time_str
        self.entry_id = entry_id or uuid.uuid4().hex[:12]


class TimestampEditDialog(QDialog):
    def __init__(self, current_time: str, preview_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("修改记录时间")
        self.setFixedWidth(340)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        snippet = preview_text.strip()
        if len(snippet) > 28:
            snippet = snippet[:28] + "…"
        lbl_preview = QLabel(f"条目：{snippet}")
        lbl_preview.setObjectName("MutedHint")
        lbl_preview.setWordWrap(True)
        layout.addWidget(lbl_preview)

        layout.addWidget(QLabel("时间（HH:MM，留空则隐藏）"))
        self.input_time = QLineEdit(current_time)
        self.input_time.setPlaceholderText("例如 13:00")
        self.input_time.returnPressed.connect(self._on_accept)
        layout.addWidget(self.input_time)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("确定")
        save.setObjectName("PrimaryBtn")
        save.clicked.connect(self._on_accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self.input_time.setFocus()
        self.input_time.selectAll()

    def _on_accept(self):
        normalized = normalize_time_text(self.input_time.text())
        if normalized is None:
            QMessageBox.warning(self, "提示", "请输入有效时间，例如 13:00 或 09:30。")
            return
        self._result = normalized
        self.accept()

    def value(self) -> str:
        return getattr(self, "_result", "")


class MarginArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setMouseTracking(True)

    def sizeHint(self):
        return QSize(self.editor.margin_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_margin(event)

    def mouseMoveEvent(self, event):
        self.editor._on_margin_mouse_move(event)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if self.editor._on_margin_mouse_press(event):
            event.accept()
            return
        super().mousePressEvent(event)


class MarginTextEdit(QTextEdit):
    """共享基类：保持 1.3x 行距、对齐左栏坐标并支持子类绘制左侧标注。"""

    def __init__(self, parent=None, line_spacing_pct: int = EDITOR_LINE_SPACING_PCT):
        super().__init__(parent)
        self._line_spacing_pct = line_spacing_pct
        self._applying_format = False
        self.setObjectName("PaperEditor")
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.margin_area = MarginArea(self)

        self.document().blockCountChanged.connect(self._on_block_count_changed)
        self.document().documentLayout().documentSizeChanged.connect(lambda _=None: self.margin_area.update())
        self.verticalScrollBar().valueChanged.connect(lambda _=0: self.margin_area.update())
        self.textChanged.connect(self._on_text_changed)
        self.cursorPositionChanged.connect(self.margin_area.update)

        self.update_margin_width()
        self.apply_line_spacing(join_undo=False)

    def setPlainText(self, text: str):
        self.document().setUndoRedoEnabled(False)
        try:
            super().setPlainText(text)
            self.apply_line_spacing(join_undo=False)
        finally:
            self.document().setUndoRedoEnabled(True)
        self.update_margin_width()
        self.margin_area.update()

    def apply_line_spacing(self, join_undo: bool = True):
        if self._applying_format:
            return
        self._applying_format = True
        try:
            block = self.document().firstBlock()
            needs_fix = False
            while block.isValid():
                if int(block.blockFormat().lineHeight()) != self._line_spacing_pct:
                    needs_fix = True
                    break
                block = block.next()
            if not needs_fix:
                return

            cursor = QTextCursor(self.document())
            if join_undo:
                cursor.joinPreviousEditBlock()
            else:
                cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            fmt = QTextBlockFormat()
            fmt.setLineHeight(self._line_spacing_pct, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.mergeBlockFormat(fmt)
            cursor.endEditBlock()
        finally:
            self._applying_format = False

    def _on_block_count_changed(self, count: int):
        self.update_margin_width(count)
        self.apply_line_spacing(join_undo=True)
        self.margin_area.update()

    def _on_text_changed(self):
        self.update_margin_width()
        if not self._applying_format:
            self.apply_line_spacing(join_undo=True)
        self.margin_area.update()

    def margin_width(self) -> int:
        return 32

    def update_margin_width(self, _=0):
        empty = self.document().isEmpty()
        self.margin_area.setVisible(not empty)
        width = 0 if empty else self.margin_width()
        if width != self.viewportMargins().left():
            self.setViewportMargins(width, 0, 0, 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        rect = self.contentsRect()
        self.margin_area.setGeometry(QRect(rect.left(), rect.top(), self.margin_width(), rect.height()))

    def _margin_fonts(self):
        if IS_MACOS:
            from mac_style import system_font
            return system_font(12, tabular=True), system_font(12, QFont.Weight.Medium, tabular=True)
        base_font = QFont(self.font())
        base_font.setFamily(LATIN_FONT_NAME)
        if base_font.pixelSize() > 0:
            base_font.setPixelSize(max(11, base_font.pixelSize() - 2))
        elif base_font.pointSize() > 0:
            base_font.setPointSize(max(9, base_font.pointSize() - 2))
        active_font = QFont(base_font)
        active_font.setWeight(QFont.Weight.DemiBold)
        return base_font, active_font

    def _visible_nonempty_blocks(self, top_bound: float, bottom_bound: float):
        doc_layout = self.document().documentLayout()
        scroll_y = self.verticalScrollBar().value()
        vp_top_offset = self.viewport().y() - self.margin_area.y()
        fallback_line_h = self.fontMetrics().height()

        block = self.document().firstBlock()
        nonempty_index = 0
        while block.isValid():
            text = block.text().strip()
            b_rect = doc_layout.blockBoundingRect(block)
            top = b_rect.top() - scroll_y + vp_top_offset
            bottom = b_rect.bottom() - scroll_y + vp_top_offset
            if top > bottom_bound:
                break
            if text:
                nonempty_index += 1
                if bottom >= top_bound:
                    layout = block.layout()
                    if layout is not None and layout.lineCount() > 0:
                        line0 = layout.lineAt(0)
                        line_y = top + line0.y()
                        line_h = line0.height()
                    else:
                        line_y = top
                        line_h = fallback_line_h
                    yield nonempty_index, block, QRectF(0, line_y, self.margin_area.width() - 10, line_h)
            block = block.next()

    def _hit_test_block(self, pos_y: float) -> Optional[QTextBlock]:
        for _, block, rect in self._visible_nonempty_blocks(pos_y - 4.0, pos_y + 4.0):
            if rect.top() - 2 <= pos_y <= rect.bottom() + 2:
                return block
        return None

    def _on_margin_mouse_move(self, event):
        pass

    def _on_margin_mouse_press(self, event) -> bool:
        return False

    def paint_margin(self, event):
        painter = QPainter(self.margin_area)
        painter.fillRect(event.rect(), self.palette().color(QPalette.ColorRole.Base))
        base_font, active_font = self._margin_fonts()
        active_block_num = self.textCursor().blockNumber() if self.hasFocus() else -1

        for nonempty_index, block, rect in self._visible_nonempty_blocks(
            event.rect().top(), event.rect().bottom()
        ):
            is_active = block.blockNumber() == active_block_num
            painter.setFont(active_font if is_active else base_font)
            self._paint_block_label(painter, nonempty_index, block, rect, is_active)
        painter.end()

    def _paint_block_label(self, painter: QPainter, index: int, block: QTextBlock, rect: QRectF, is_active: bool):
        raise NotImplementedError


class NumberedTextEdit(MarginTextEdit):
    """自动编号纸感编辑器：用于工作计划与生活计划。"""

    def margin_width(self) -> int:
        digits = max(2, len(str(max(1, self.document().blockCount()))) + 1)
        return 8 + self.fontMetrics().horizontalAdvance("9") * digits + 10

    def _paint_block_label(self, painter: QPainter, index: int, block: QTextBlock, rect: QRectF, is_active: bool):
        painter.setPen(self.palette().color(QPalette.ColorRole.Text) if is_active else QColor("#85858e"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{index}.")


class TimestampTextEdit(MarginTextEdit):
    """自动时间标记编辑器：每写一行记录该行书写时间，支持点击左侧时间修改。"""

    timestamps_changed = pyqtSignal()

    def __init__(
        self,
        parent=None,
        line_spacing_pct: int = EDITOR_LINE_SPACING_PCT,
        time_provider: Optional[Callable[[], str]] = None,
    ):
        self._time_provider = time_provider or (lambda: datetime.now().strftime("%H:%M"))
        self._loading_entries = False
        super().__init__(parent, line_spacing_pct=line_spacing_pct)
        self.margin_area.setToolTip("")

    def margin_width(self) -> int:
        return 8 + self.fontMetrics().horizontalAdvance("00:00") + 12

    def set_entries(self, entries: List[Dict[str, str]]):
        self._loading_entries = True
        try:
            text = "\n".join(str(item.get("text", "")).rstrip("\r\n") for item in entries)
            self.setPlainText(text)
            block = self.document().firstBlock()
            idx = 0
            while block.isValid():
                if block.text().strip():
                    ts = str(entries[idx].get("time", "")).strip() if idx < len(entries) else ""
                    eid = str(entries[idx].get("id", "")).strip() if idx < len(entries) else ""
                    block.setUserData(TimestampBlockData(ts, eid))
                else:
                    block.setUserData(None)
                idx += 1
                block = block.next()
        finally:
            self._loading_entries = False
        self.update_margin_width()
        self.margin_area.update()

    def get_entries(self) -> List[Dict[str, str]]:
        entries = []
        block = self.document().firstBlock()
        while block.isValid():
            text = block.text()
            data = block.userData()
            if isinstance(data, TimestampBlockData) and text.strip():
                entries.append({"id": data.entry_id, "time": data.time_str, "text": text})
            else:
                entries.append({"time": "", "text": text})
            block = block.next()
        return entries

    def _sync_timestamps(self):
        if self._loading_entries:
            return
        now_ts = self._time_provider()
        block = self.document().firstBlock()
        while block.isValid():
            text = block.text().strip()
            data = block.userData()
            ts = data.time_str if isinstance(data, TimestampBlockData) else None
            eid = data.entry_id if isinstance(data, TimestampBlockData) else ""

            if not text:
                # 在已有内容行的开头按回车时，Qt 会把旧行的 userData 留在空行上，需顺延给下方新块
                nxt = block.next()
                if ts is not None and nxt.isValid() and nxt.text().strip() and nxt.userData() is None:
                    nxt.setUserData(TimestampBlockData(ts, eid))
                if data is not None:
                    block.setUserData(None)
            elif data is None:
                block.setUserData(TimestampBlockData(now_ts))
            block = block.next()

    def _on_block_count_changed(self, count: int):
        self._sync_timestamps()
        super()._on_block_count_changed(count)

    def _on_text_changed(self):
        if not self._applying_format:
            self._sync_timestamps()
        super()._on_text_changed()

    def _on_margin_mouse_move(self, event):
        block = self._hit_test_block(event.position().y())
        if block is not None:
            self.margin_area.setCursor(Qt.CursorShape.PointingHandCursor)
            self.margin_area.setToolTip("点击修改该条记录的时间")
        else:
            self.margin_area.unsetCursor()
            self.margin_area.setToolTip("")

    def _on_margin_mouse_press(self, event) -> bool:
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        block = self._hit_test_block(event.position().y())
        if block is None:
            return False
        data = block.userData()
        current = data.time_str if isinstance(data, TimestampBlockData) else ""
        dialog = TimestampEditDialog(current or self._time_provider(), block.text(), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            eid = data.entry_id if isinstance(data, TimestampBlockData) else ""
            block.setUserData(TimestampBlockData(dialog.value(), eid))
            self.margin_area.update()
            self.timestamps_changed.emit()
        return True

    def _paint_block_label(self, painter: QPainter, index: int, block: QTextBlock, rect: QRectF, is_active: bool):
        data = block.userData()
        ts = data.time_str if isinstance(data, TimestampBlockData) else ""
        if ts:
            painter.setPen(self.palette().color(QPalette.ColorRole.Text) if is_active else QColor("#85858e"))
            label = ts
        else:
            painter.setPen(QColor("#CBD5E1"))
            label = "·"
        painter.drawText(rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)
