import os
import struct
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import database
from database import PetFlowDB
from main import claim_instance, create_app_icon
from main_window import MainWindow


class RegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.db = PetFlowDB(":memory:")
        self.addCleanup(self.db.close)
        self.settings = QSettings(os.path.join(tmp.name, "test.ini"), QSettings.Format.IniFormat)
        settings = patch("main_window.QSettings", return_value=self.settings)
        settings.start()
        self.addCleanup(settings.stop)

    def test_second_launch_signals_first(self):
        with patch.dict(os.environ, APPDATA=self.folder, HOME=self.folder, XDG_DATA_HOME=self.folder):
            lock, server = claim_instance(self.app)
            try:
                self.assertIsNone(claim_instance(self.app))
                QTest.qWait(100)
                self.assertTrue(server.hasPendingConnections())
                server.nextPendingConnection().deleteLater()
            finally:
                server.close()
                lock.unlock()

    def test_rollover(self):
        win = MainWindow(self.db)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        win.today_key = yesterday
        win.load_date_view(yesterday)
        win.txt_summary.setPlainText("pending")
        win._refresh_today()
        self.assertEqual(win.selected_date, date.today().isoformat())
        self.assertEqual(self.db.get_record(yesterday)["summary"], "pending")
        self.assertEqual(win.txt_summary.toPlainText(), "")
        win.load_date_view("2020-01-01")
        win.today_key = yesterday
        win._refresh_today()
        self.assertEqual(win.selected_date, "2020-01-01")
        win.deleteLater()

    def test_lotus_poll_and_undo(self):
        day = date.today().isoformat()
        self.db.save_active_habit(dict(self.db.get_active_habit(), companion_type="lotus"))
        self.db.toggle_habit_checkin(day)
        self.db.conn.execute("UPDATE companion_progress SET checked_dates='[]', check_in_count=0")
        self.db._migrate_sync_metadata()
        self.assertTrue(self.db.get_lamp_stats(day)["is_checked_on_date"])
        self.db.toggle_habit_checkin(day)
        win = MainWindow(self.db)
        self.settings.setValue("sync/url", "https://example.invalid")
        for checked in (1, 0):
            row = dict(date_key=day, checked=checked,
                       updated_at=f"2099-01-0{2-checked}T00:00:00.000Z")
            response = {"data": {"habit_checkins": [row]}}
            with patch("sync_client.sync_with_cloud", return_value=response):
                win.sync_poll_timer.timeout.emit()
                self.assertTrue(win._sync_worker.wait(2000))
                QTest.qWait(50)
            self.assertEqual(win.btn_checkin.objectName() == "CheckedBtn", bool(checked))
            self.assertEqual(self.db.get_lamp_stats(day)["base_checkins"], checked)
        win.deleteLater()

    def test_toggle_keeps_own_timestamp(self):
        with patch("database.utc_now_iso", return_value="2030-01-01T00:00:00.000Z"):
            self.db.toggle_habit_checkin("2026-01-01")
        self.assertEqual(self.db.export_sync_payload()["habit_checkins"][0]["updated_at"],
                         "2030-01-01T00:00:00.000Z")

    def test_macos_app_data_dir(self):
        fake_home = os.path.join(self.folder, "mac_home")
        with patch.object(database.os, "name", "posix"), \
                patch.object(database.sys, "platform", "darwin"), \
                patch("database.os.path.expanduser", side_effect=lambda p: p.replace("~", fake_home, 1)):
            data_dir = database.get_app_data_dir()
            expected = os.path.join(os.path.abspath(fake_home), "Library", "Application Support", "PetFlow")
            self.assertEqual(data_dir, expected)
            self.assertTrue(os.path.isdir(data_dir))

    def test_quick_charge_while_hidden(self):
        win = MainWindow(self.db)
        win.hide()
        before = self.db.get_lamp_stats(win.selected_date)["total_micro"]
        win.quick_charge_once("菜单栏快速充能")
        after = self.db.get_lamp_stats(win.selected_date)
        self.assertEqual(after["total_micro"], before + 1)
        self.assertEqual(after["date_micro_items"][-1]["note"], "菜单栏快速充能")
        win.deleteLater()

    def test_macos_icon_assets(self):
        assets_dir = os.path.dirname(os.path.abspath(__file__))
        icns_path = os.path.join(assets_dir, "petflow.icns")
        png_path = os.path.join(assets_dir, "petflow.png")
        self.assertTrue(os.path.isfile(png_path))
        self.assertTrue(os.path.isfile(icns_path))
        with open(icns_path, "rb") as f:
            raw = f.read()
        magic, declared_len = struct.unpack(">4sI", raw[:8])
        self.assertEqual(magic, b"icns")
        self.assertEqual(declared_len, len(raw))
        self.assertFalse(create_app_icon().isNull())
