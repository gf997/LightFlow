# -*- coding: utf-8 -*-
"""
PetFlow 极简纸感 Fluent QSS 样式定义
"""
import sys

IS_MACOS = sys.platform == "darwin"

UI_FONT_NAME = "PingFang SC" if IS_MACOS else "Microsoft YaHei UI"
LATIN_FONT_NAME = "SF Pro Text" if IS_MACOS else "Segoe UI"
MONO_FONT_NAME = "SF Mono" if IS_MACOS else "Consolas"

# 英文、数字与标点优先使用系统西文字体（避免全角中圆点过宽），中文自然回落至系统无衬线中文字体
FONT_FAMILY = (
    '"SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", sans-serif'
    if IS_MACOS
    else '"Segoe UI", "Noto Sans SC", "Microsoft YaHei UI", sans-serif'
)
NUMERIC_FONT_FAMILY = (
    '"SF Pro Text", "SF Mono", "Menlo", sans-serif'
    if IS_MACOS
    else '"Segoe UI", "Consolas", sans-serif'
)
EDITOR_LINE_SPACING_PCT = 145 if IS_MACOS else 130

APP_STYLESHEET = f"""
QMainWindow, QWidget#RootContainer, QDialog {{
    background-color: #F3F5F8;
    font-family: {FONT_FAMILY};
    font-size: 16px;
    color: #1E293B;
}}

QFrame#Card, QFrame#CleanCard {{
    background-color: #FFFFFF;
    border: 1px solid #E6EAF0;
    border-radius: 12px;
}}

QFrame#HistoryBanner {{
    background-color: #FFFBEB;
    border: 1px solid #FDE68A;
    border-radius: 8px;
}}

QFrame#VDivider {{
    background-color: #EEF2F6;
    max-width: 1px;
    min-width: 1px;
}}

QFrame#HDivider {{
    background-color: #EEF2F6;
    max-height: 1px;
    min-height: 1px;
}}

QSplitter::handle {{
    background-color: transparent;
}}

QSplitter::handle:hover {{
    background-color: #CBD5E1;
    border-radius: 2px;
}}

QLabel#SectionTitle, QLabel#CardTitle {{
    font-size: 16px;
    font-weight: 700;
    color: #0F172A;
}}

QLabel#PaneTitle {{
    font-size: 15px;
    font-weight: 700;
    color: #334155;
}}

QLabel#MutedHint, QLabel#PaneMeta {{
    font-size: 13px;
    color: #64748B;
}}

QPlainTextEdit#PaperEditor, QTextEdit#PaperEditor {{
    background-color: #FFFFFF;
    border: none;
    outline: none;
    padding: 4px 8px 4px 2px;
    font-family: {FONT_FAMILY};
    font-size: 16px;
    color: #1E293B;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}}

QLineEdit, QComboBox {{
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    outline: none;
    padding: 7px 10px;
    font-size: 16px;
    color: #1E293B;
}}

QLineEdit:focus, QComboBox:focus {{
    background-color: #FFFFFF;
    border: 1px solid #2563EB;
}}

QLineEdit#InlineAdd {{
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 14px;
    color: #1E293B;
}}

QLineEdit#InlineAdd:focus {{
    background-color: #FFFFFF;
    border: 1px solid #93C5FD;
}}

QLineEdit#MicroNoteInput {{
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 4px 7px;
    font-size: 12px;
    color: #334155;
}}

QLineEdit#MicroNoteInput:focus {{
    background-color: #FFFFFF;
    border: 1px solid #F59E0B;
}}

QPushButton {{
    border-radius: 8px;
    outline: none;
    padding: 6px 12px;
    font-size: 13px;
    font-weight: 600;
    border: 1px solid #E2E8F0;
    background-color: #FFFFFF;
    color: #334155;
}}

QPushButton:hover {{
    background-color: #F8FAFC;
    border-color: #CBD5E1;
}}

QPushButton:pressed {{
    background-color: #F1F5F9;
}}

QPushButton#PrimaryInkBtn {{
    background-color: #0F172A;
    color: #FFFFFF;
    border: none;
}}

QPushButton#PrimaryInkBtn:hover {{
    background-color: #1E293B;
}}

QPushButton#PrimaryBtn {{
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: #1D4ED8;
}}

QPushButton#CompactBtn {{
    padding: 4px 9px;
    font-size: 12px;
    border: 1px solid #E2E8F0;
    background-color: #F8FAFC;
    color: #334155;
}}

QPushButton#CompactBtn:hover {{
    background-color: #F1F5F9;
    border-color: #CBD5E1;
}}

QPushButton#FocusQuickBtn {{
    padding: 5px 6px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 7px;
    border: none;
    background-color: #F1F5F9;
    color: #334155;
}}

QPushButton#FocusQuickBtn:hover {{
    background-color: #DBEAFE;
    color: #1D4ED8;
}}

QPushButton#NavIconBtn {{
    padding: 0px;
    font-size: 18px;
    font-weight: 700;
    border-radius: 6px;
    border: 1px solid transparent;
    background-color: transparent;
    color: #64748B;
}}

QPushButton#NavIconBtn:hover {{
    background-color: #F1F5F9;
    color: #0F172A;
}}

QPushButton#FocusPeriodBtn {{
    padding: 3px 8px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 6px;
    border: none;
    background-color: transparent;
    color: #64748B;
}}

QPushButton#FocusPeriodBtn:hover {{
    background-color: #F1F5F9;
    color: #0F172A;
}}

QPushButton#FocusPeriodActiveBtn {{
    padding: 3px 8px;
    font-size: 12px;
    font-weight: 700;
    border-radius: 6px;
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: none;
}}

QPushButton#FocusWriteActiveBtn {{
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    padding: 3px 8px;
    font-size: 12px;
}}

QPushButton#FocusWriteActiveBtn:hover {{
    background-color: #DBEAFE;
}}

QPushButton#LampActionBtn {{
    background-color: #FFFBEB;
    color: #92400E;
    border: 1px solid #FDE68A;
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#LampActionBtn:hover {{
    background-color: #FEF3C7;
    border-color: #FCD34D;
}}

QPushButton#CheckedBtn {{
    background-color: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#CheckedBtn:hover {{
    background-color: #D1FAE5;
}}

QPushButton#MicroPlusBtn {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #F59E0B, stop:1 #D97706);
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#MicroPlusBtn:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FBBF24, stop:1 #EA580C);
}}

QPushButton#MicroPlusBtn:pressed {{
    background: #B45309;
}}

QPushButton#SyncBtnOk {{
    background-color: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
}}

QPushButton#SyncBtnOk:hover {{
    background-color: #D1FAE5;
}}

QPushButton#SyncBtnErr {{
    background-color: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}}

QPushButton#GhostLink {{
    background-color: transparent;
    border: none;
    border-radius: 6px;
    color: #64748B;
    padding: 3px 7px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#GhostLink:hover {{
    background-color: #F1F5F9;
    color: #0F172A;
}}

QPushButton#UndoLinkBtn {{
    background-color: transparent;
    border: none;
    border-radius: 5px;
    color: #2563EB;
    padding: 2px 6px;
    font-size: 12px;
    font-weight: 700;
}}

QPushButton#UndoLinkBtn:hover {{
    background-color: #EFF6FF;
}}

QWidget#BacklogRow {{
    border-radius: 6px;
}}

QWidget#BacklogRow:hover {{
    background-color: #F8FAFC;
}}

QWidget#BacklogRow QPushButton#RowDeleteBtn {{
    background-color: transparent;
    border: none;
    border-radius: 5px;
    padding: 0px;
    font-size: 14px;
    color: transparent;
}}

QWidget#BacklogRow:hover QPushButton#RowDeleteBtn {{
    color: #94A3B8;
}}

QWidget#BacklogRow QPushButton#RowDeleteBtn:hover {{
    color: #EF4444;
    background-color: #FEE2E2;
}}

QProgressBar#FocusProgressBar {{
    border: none;
    background-color: #EEF2F6;
    border-radius: 3px;
    height: 6px;
}}

QProgressBar#FocusProgressBar::chunk {{
    border-radius: 3px;
    background-color: #2563EB;
}}

QCheckBox {{
    font-size: 16px;
    spacing: 6px;
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1.5px solid #CBD5E1;
    background-color: #FFFFFF;
}}

QCheckBox::indicator:hover {{
    border-color: #94A3B8;
}}

QCheckBox::indicator:checked {{
    background-color: #2563EB;
    border-color: #2563EB;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 2px 0;
}}

QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 3px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}
"""
