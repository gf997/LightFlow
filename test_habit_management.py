"""Regression tests for renaming, deliberate switching and local recovery."""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog

from database import PetFlowDB
from main_window import HabitSwitchDialog


class HabitManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "db.sqlite")
        self.db = PetFlowDB(self.path)
        self.addCleanup(self.db.close)
        self.db.rename_habit("阅读")
        for i in range(1, 19):
            self.db.toggle_habit_checkin(f"2026-03-{i:02d}")
        for _ in range(15):
            self.db.add_micro_checkin("2026-03-18", "备注")
        self.initial = self.db.export_sync_payload()

    def test_first_sync_keeps_existing_cloud_habit(self):
        with tempfile.TemporaryDirectory() as root:
            fresh = PetFlowDB(str(Path(root) / "fresh.db"))
            try:
                cloud = dict(self.initial["habit"], updated_at="2024-01-01T00:00:00.000000Z")
                self.assertLess(fresh.export_sync_payload()["habit"]["updated_at"], cloud["updated_at"])
                fresh.merge_sync_payload(dict(self.initial, habit=cloud))
                self.assertEqual(fresh.export_sync_payload()["habit"], cloud)
                self.assertEqual(fresh.get_lamp_stats()["base_checkins"], 18)
                fresh.rename_habit("夜读")
                self.assertGreater(fresh.export_sync_payload()["habit"]["updated_at"], cloud["updated_at"])
            finally:
                fresh.close()

    def test_rename_preserves_dates_and_sync_timestamps(self):
        dlg = HabitSwitchDialog(self.db)
        self.assertEqual(dlg.mode.currentIndex(), 0)
        dlg.input_habit.setText("运动")
        dlg.save.click()
        self.assertEqual(dlg.result(), QDialog.DialogCode.Accepted)
        result = self.db.export_sync_payload()
        self.assertEqual(result.pop("habit")["habit_name"], "运动")
        self.assertEqual(result, {k: v for k, v in self.initial.items() if k != "habit"})
        self.assertEqual(self.db.get_lamp_stats()["total_lamps"], 21)
        self.assertFalse(self.db.list_habit_archives())
        self.db.merge_sync_payload(self.initial)
        self.assertEqual(self.db.get_active_habit()["habit_name"], "运动")

    def test_rename_during_sync_does_not_overwrite_new_dates(self):
        dlg = HabitSwitchDialog(self.db)
        self.db.merge_sync_payload(
            {"habit_checkins": [dict(date_key="2026-03-19", checked=1, updated_at="2026-03-19T12:00:00Z")]}
        )
        dlg.input_habit.setText("散步")
        dlg.save.click()
        self.assertEqual(self.db.get_lamp_stats()["base_checkins"], 19)

    def test_legacy_name_change_cannot_clear_progress(self):
        self.db.save_active_habit(dict(self.db.get_active_habit(), habit_name="散步", checked_dates=[]))
        self.assertEqual(self.db.export_sync_payload()["habit_checkins"], self.initial["habit_checkins"])

    def test_cancel_switch_no_change(self):
        dlg = HabitSwitchDialog(self.db)
        dlg.mode.setCurrentIndex(1)
        self.assertFalse(dlg.save.isEnabled())
        dlg.input_new.setText("阅读")
        self.assertFalse(dlg.save.isEnabled())
        dlg.input_new.setText("游泳")
        with patch.object(dlg, "_confirm", return_value=False) as confirm:
            dlg.save.click()
            confirm.assert_called_once()
        self.assertEqual(self.db.export_sync_payload(), self.initial)
        self.assertEqual(self.db.list_habit_archives(), [])

    def test_switch_and_restore_after_restart(self):
        dlg = HabitSwitchDialog(self.db)
        dlg.mode.setCurrentIndex(1)
        dlg.input_new.setText("游泳")
        with patch.object(dlg, "_confirm", return_value=True):
            dlg.save.click()
        self.assertEqual(self.db.get_lamp_stats()["base_checkins"], 0)
        self.assertEqual(self.db.get_lamp_stats()["bonus_lamps"], 3)
        self.db.merge_sync_payload(self.initial)
        self.assertEqual(self.db.get_lamp_stats()["base_checkins"], 0)
        self.db.toggle_habit_checkin("2026-03-21")
        db = PetFlowDB(self.path)
        self.addCleanup(db.close)
        history = HabitSwitchDialog(db)
        history.mode.setCurrentIndex(2)
        with patch.object(history, "_confirm", return_value=True):
            history.save.click()
        self.assertEqual(db.get_active_habit()["habit_name"], "阅读")
        self.assertEqual(db.get_lamp_stats()["total_lamps"], 21)
        self.assertEqual(db.list_habit_archives()[0]["checked_dates"], ["2026-03-21"])
        self.assertEqual(db.export_sync_payload()["micro_checkins"], self.initial["micro_checkins"])

    def test_stale_dialog_rejected(self):
        version = self.db.get_active_habit()["updated_at"]
        self.db.rename_habit("写作")
        with self.assertRaises(ValueError):
            self.db.switch_habit("游泳", expected_version=version)
        self.assertEqual(self.db.get_active_habit()["habit_name"], "写作")
        self.assertEqual(self.db.get_lamp_stats()["base_checkins"], 18)

    def test_transaction_rollback(self):
        with patch.object(self.db, "_refresh_checkin_cache", side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.db.switch_habit("写作")
        self.assertEqual(self.db.export_sync_payload(), self.initial)
        self.assertFalse(self.db.list_habit_archives())

    def test_old_device_bulk_reset_can_be_recovered(self):
        ts = "2099-01-01T00:00:00.000000Z"
        event = {
            "habit": dict(habit_name="游泳", updated_at=ts),
            "habit_checkins": [
                dict(row, checked=0, updated_at=ts) for row in self.initial["habit_checkins"]
            ],
        }
        self.db.merge_sync_payload(event)
        self.db.merge_sync_payload(event)
        self.assertEqual(len(self.db.list_habit_archives()), 1)
        self.assertEqual(len(self.db.list_habit_archives()[0]["checked_dates"]), 18)
