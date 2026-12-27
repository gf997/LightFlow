"""PetFlow 主窗口与系统托盘 / macOS 菜单栏入口。"""

import hashlib
import os
import sys

from PySide6.QtCore import QEvent, QLockFile, QObject, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMenuBar, QSystemTrayIcon

from database import APP_DISPLAY_NAME, PetFlowDB, get_app_data_dir
from main_window import MainWindow
from styles import APP_STYLESHEET


def _resource_base_dir() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def create_app_icon() -> QIcon:
    assets_dir = _resource_base_dir()
    if sys.platform == "darwin":
        candidates = ("petflow.png", "petflow.icns", "petflow.ico")
    elif os.name == "nt":
        candidates = ("petflow.ico", "petflow.png")
    else:
        candidates = ("petflow.png", "petflow.ico")

    for filename in candidates:
        icon_path = os.path.join(assets_dir, filename)
        if os.path.isfile(icon_path):
            icon = QIcon(icon_path)
            if not icon.isNull():
                return icon

    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#d8c3ae"))
    painter.setPen(QColor("#b4977e"))
    painter.drawEllipse(8, 12, 48, 44)
    painter.setBrush(QColor("#544943"))
    painter.drawEllipse(20, 28, 7, 7)
    painter.drawEllipse(37, 28, 7, 7)
    painter.end()
    return QIcon(pix)


def claim_instance(app):
    folder = get_app_data_dir()
    name = "PetFlow-" + hashlib.sha256(os.path.normcase(folder).encode()).hexdigest()[:20]
    lock = QLockFile(os.path.join(folder, "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        client = QLocalSocket()
        client.connectToServer(name)
        if client.waitForConnected(1000):
            client.disconnectFromServer()
        return None
    if os.name != "nt":
        QLocalServer.removeServer(name)
    server = QLocalServer(app)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    try:
        if not server.listen(name):
            raise RuntimeError(server.errorString())
    except Exception:
        lock.unlock()
        raise
    return lock, server


class _MacDockActivateFilter(QObject):
    """macOS 点击 Dock 图标时立即唤起已隐藏的主窗口。"""

    def __init__(self, on_activate, parent=None):
        super().__init__(parent)
        self._on_activate = on_activate

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ApplicationActivate:
            self._on_activate()
        return super().eventFilter(obj, event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    instance = claim_instance(app)
    if instance is None:
        return
    lock, server = instance
    app.setQuitOnLastWindowClosed(False)
    if sys.platform == "darwin":
        from mac_style import system_font

        app.setFont(system_font())
    else:
        app.setStyleSheet(APP_STYLESHEET)

    icon = create_app_icon()
    app.setWindowIcon(icon)

    db = PetFlowDB()
    if sys.platform == "darwin":
        from mac_window import MacWindow

        main_win = MacWindow(db)
    else:
        main_win = MainWindow(db)

    def show_main():
        if main_win.isMinimized():
            main_win.showNormal()
        else:
            main_win.show()
        main_win.raise_()
        main_win.activateWindow()

    def restore_existing():
        while server.hasPendingConnections():
            server.nextPendingConnection().deleteLater()
        show_main()

    server.newConnection.connect(restore_existing)
    if server.hasPendingConnections():
        QTimer.singleShot(0, restore_existing)

    def hide_to_tray():
        main_win.hide()

    def quick_charge():
        main_win.quick_charge_once()

    def toggle_today_lamp():
        main_win.toggle_checkin_for_selected_date()

    def sync_now():
        url = str(main_win.settings.value("sync/url", "")).strip()
        if url:
            main_win._trigger_cloud_sync(manual=True)
        else:
            show_main()
            main_win._open_cloud_sync_dialog()

    tray = None

    def quit_app():
        main_win._quitting = True
        app.quit()

    main_win.hide_to_tray_requested.connect(hide_to_tray)

    dock_filter = None
    menu_bar = None
    if sys.platform == "darwin":

        def _on_dock_activate():
            if not main_win.isVisible() or main_win.isMinimized():
                show_main()

        dock_filter = _MacDockActivateFilter(_on_dock_activate, app)
        app.installEventFilter(dock_filter)

        menu_bar = QMenuBar(None)

        def command(menu, title, keys, callback):
            action = menu.addAction(title)
            action.setMenuRole(QAction.MenuRole.NoRole)
            if keys:
                action.setShortcut(keys)
            action.triggered.connect(lambda _=False: callback())
            return action

        file_menu = menu_bar.addMenu("文件")
        command(file_menu, "复制当日", "Ctrl+Shift+C", main_win._copy_current_day)
        command(file_menu, "导出全部记录…", "Ctrl+Alt+E", main_win._export_all_txt)
        command(file_menu, "云同步设置…", "Ctrl+,", main_win._open_cloud_sync_dialog)
        edit_menu = menu_bar.addMenu("编辑")
        for title, shortcut, op in [
            ("撤销", "Ctrl+Z", "undo"),
            ("重做", "Ctrl+Shift+Z", "redo"),
            ("剪切", "Ctrl+X", "cut"),
            ("拷贝", "Ctrl+C", "copy"),
            ("粘贴", "Ctrl+V", "paste"),
            ("全选", "Ctrl+A", "selectAll"),
        ]:
            command(
                edit_menu, title, shortcut, lambda op=op: getattr(app.focusWidget(), op, lambda: None)()
            )
        view_menu = menu_bar.addMenu("显示")
        command(view_menu, "显示或隐藏侧栏", "Ctrl+Meta+S", main_win.toggle_sidebar)
        command(view_menu, "前一天", "Ctrl+[", lambda: main_win._change_selected_date(-1))
        command(view_menu, "后一天", "Ctrl+]", lambda: main_win._change_selected_date(1))
        command(view_menu, "回到今天", "Ctrl+T", main_win._go_to_today)
        view_menu.addSeparator()
        for i, (key, title) in enumerate(
            [
                ("work", "工作计划"),
                ("life", "生活计划"),
                ("progress", "快速记录进展"),
                ("summary", "小结与复盘"),
            ],
            1,
        ):
            command(
                view_menu,
                title if key == "progress" else "放大或还原" + title,
                "Ctrl+" + str(i),
                lambda key=key: main_win.focus_quick() if key == "progress" else main_win._toggle_focus_writing(key),
            )
        window_menu = menu_bar.addMenu("窗口")

        act_menu_show = QAction("显示主窗口", menu_bar)
        act_menu_show.triggered.connect(show_main)
        window_menu.addAction(act_menu_show)

        window_menu.addSeparator()

        act_menu_charge = QAction("充能 +1", menu_bar)
        act_menu_charge.setShortcut("Ctrl+Shift+E")
        act_menu_charge.triggered.connect(quick_charge)
        window_menu.addAction(act_menu_charge)

        act_menu_lamp = QAction("点亮或撤销所选日期", menu_bar)
        act_menu_lamp.setShortcut("Ctrl+Shift+L")
        act_menu_lamp.triggered.connect(toggle_today_lamp)
        window_menu.addAction(act_menu_lamp)

        act_menu_sync = QAction("立即云同步", menu_bar)
        act_menu_sync.setShortcut("Ctrl+Shift+S")
        act_menu_sync.triggered.connect(sync_now)
        window_menu.addAction(act_menu_sync)

        window_menu.addSeparator()

        act_menu_hide = QAction("隐藏到菜单栏", menu_bar)
        act_menu_hide.setShortcut("Ctrl+W")
        act_menu_hide.triggered.connect(hide_to_tray)
        window_menu.addAction(act_menu_hide)

        act_menu_quit = QAction(f"退出 {APP_DISPLAY_NAME}", menu_bar)
        act_menu_quit.setShortcut("Ctrl+Q")
        act_menu_quit.setMenuRole(QAction.MenuRole.QuitRole)
        act_menu_quit.triggered.connect(quit_app)
        window_menu.addAction(act_menu_quit)

    if QSystemTrayIcon.isSystemTrayAvailable():
        tray_icon = QIcon.fromTheme("lightbulb.fill") if sys.platform == "darwin" else icon
        if sys.platform == "darwin" and not tray_icon.isNull():
            tray_icon.setIsMask(True)
        tray = QSystemTrayIcon(icon if tray_icon.isNull() else tray_icon, app)
        tray.setToolTip(f"{APP_DISPLAY_NAME} 努力点灯")
        tray_menu = QMenu()
        act_open = QAction("打开主窗口", tray_menu)
        act_open.triggered.connect(show_main)
        act_charge = QAction("充能 +1", tray_menu)
        act_charge.triggered.connect(quick_charge)
        act_quit = QAction(f"退出 {APP_DISPLAY_NAME}", tray_menu)
        act_quit.triggered.connect(quit_app)
        tray_menu.addAction(act_open)
        tray_menu.addAction(act_charge)
        tray_menu.addSeparator()
        tray_menu.addAction(act_quit)
        tray.setContextMenu(tray_menu)
        tray.activated.connect(
            lambda reason: show_main() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None
        )
        tray.show()

    def save_on_exit():
        main_win._quitting = True
        if main_win.autosave_timer.isActive():
            main_win._save_text_fields()
        if hasattr(main_win, "pomodoro"):
            main_win.pomodoro.save_on_quit()
        main_win.save_view_state()
        if tray is not None:
            tray.hide()
        main_win.sync_poll_timer.stop()
        main_win.sync_debounce_timer.stop()
        worker = main_win._sync_worker
        if worker is not None and worker.isRunning():
            worker.wait()

    app.aboutToQuit.connect(save_on_exit)
    main_win.show()
    try:
        result = app.exec()
    finally:
        # Qt sends close events during quit. Close SQLite only after the event loop exits.
        server.close()
        lock.unlock()
        db.close()
    sys.exit(result)


if __name__ == "__main__":
    main()
