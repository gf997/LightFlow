import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from database import PetFlowDB
from mac_window import MacWindow


class MacWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings = QSettings(str(Path(tmp.name) / "preview.ini"), QSettings.Format.IniFormat)
        settings = patch("main_window.QSettings", return_value=self.settings)
        settings.start()
        self.addCleanup(settings.stop)
        self.db = PetFlowDB(":memory:")
        self.addCleanup(self.db.close)
        self.win = MacWindow(self.db)
        self.win.show()
        self.win.activateWindow()
        QTest.qWait(20)

    def tearDown(self):
        self.win._quitting = True
        self.win.close()
        self.win.deleteLater()
        QTest.qWait(5)

    def test_lightflow_card(self):
        w = self.win
        self.assertEqual(w.windowTitle(), "LightFlow")
        self.db.rename_habit("健康生活")
        w._refresh_lamp_ui()
        for width in (1760, 914, 1220, 1760):
            w.resize(width, 800)
            self.app.processEvents()
            self.assertTrue(w.badge.isVisible())
            self.assertTrue(w.habit_panel.isAncestorOf(w.lamp_grid.round))
            self.assertFalse(w.lamp_grid.isAncestorOf(w.lamp_grid.round))
            self.assertGreater(w.btn_checkin.width(), w.info_width - 5)
            if width == 1760:
                self.assertGreater(w.badge.x(), w.lbl_habit_title.geometry().right())
                self.assertEqual(w.lbl_habit_title.text(), "健康生活")
        w.btn_checkin.click()
        self.assertEqual(w.btn_checkin.text(), "今日已打卡")
        self.assertEqual(w.days.value, 1)

    def test_daily_edit_and_restore(self):
        w = self.win
        w.txt_work_plans.setPlainText("一\n二")
        w.txt_life_plans.setPlainText("三")
        w.txt_progress.setPlainText("写作\n读书")
        w.txt_summary.setPlainText("完成")
        w._change_selected_date(-1)
        self.assertTrue(w.history_banner.isVisible())
        self.assertEqual(w.txt_summary.toPlainText(), "")
        w._go_to_today()
        self.assertEqual(w.txt_work_plans.toPlainText(), "一\n二")
        self.assertEqual(w.txt_life_plans.toPlainText(), "三")
        self.assertEqual(w.txt_summary.toPlainText(), "完成")
        self.assertTrue(w.txt_progress.get_entries()[0]["time"])
        self.assertIn("写作", self.db.build_all_records_txt())
        w.txt_progress.clear()
        self.assertTrue(w.txt_progress.margin_area.isHidden())

    def test_lamp_and_charge(self):
        w = self.win
        w.btn_checkin.click()
        self.assertTrue(w.btn_checkin.checked_today)
        for i in range(5):
            w.input_micro_note.setText(str(i))
            w.btn_micro_plus.click()
        self.assertEqual(w.lamp_grid._current, 2)
        w.btn_micro_undo.click()
        self.assertEqual(w.lamp_grid._current, 1)
        w.btn_checkin.click()
        self.assertFalse(w.btn_checkin.checked_today)
        self.assertEqual(w.lamp_grid._current, 0)

    @patch("mac_checkin.reduced_motion", return_value=False)
    def test_counter_reverses_in_place(self, _motion):
        w = self.win
        ring = w.lamp_grid
        w.btn_checkin.click()
        self.assertEqual((ring.count.text(), ring.count.direction), ("1", 1))
        ring.animation.setCurrentTime(235)
        ring.count.animation.setCurrentTime(150)
        partial = ring.fraction()
        w.btn_checkin.click()
        self.assertEqual((ring.count.text(), ring.count.direction), ("0", -1))
        self.assertAlmostEqual(ring.fraction(), partial)
        self.assertEqual(ring.count.animation.currentTime(), 210)
        self.assertEqual(w.days.direction, -1)
        w._adjust_focus_minutes(25)
        self.assertEqual(w.lbl_focus_summary.direction, 1)
        w.btn_focus_undo.click()
        self.assertEqual(w.lbl_focus_summary.direction, -1)

    @patch("mac_checkin.reduced_motion", return_value=False)
    def test_reward_and_round_wrap_both_ways(self, _motion):
        w = self.win
        for i in range(1, 30):
            self.db.toggle_habit_checkin(w.calendar.selectedDate().addDays(-i).toString("yyyy-MM-dd"))
        for _ in range(4):
            self.db.add_micro_checkin(w.today_key)
        w._refresh_lamp_ui()
        w.btn_micro_plus.click()
        self.assertEqual(w.lamp_grid._current, 0)
        self.assertEqual(w.lamp_grid.round.text(), "第 2 轮")
        self.assertEqual(w.lamp_grid.wrap, 1)
        self.assertEqual(w.charge_meter.wrap, 1)
        self.assertEqual(w.remainder.direction, 1)
        self.assertEqual(w.lamp_grid.count.direction, 1)
        self.assertEqual(w.daily_charge.direction, 1)
        w.btn_micro_undo.click()
        self.assertEqual(w.lamp_grid._current, 29)
        self.assertEqual(w.lamp_grid.wrap, -1)
        self.assertEqual(w.charge_meter.wrap, -1)
        self.assertEqual(w.lamp_grid.count.direction, -1)
        self.assertEqual(w.remainder.direction, -1)
        self.assertEqual(w.daily_charge.direction, -1)
        self.assertEqual(w.sun_count.value, 1)

    @patch("mac_checkin.reduced_motion", return_value=False)
    def test_carry_and_resize(self, _motion):
        w = self.win
        w.resize(1220, 800)
        self.app.processEvents()
        for i in range(1, 10):
            self.db.toggle_habit_checkin(w.calendar.selectedDate().addDays(-i).toString("yyyy-MM-dd"))
        w._refresh_lamp_ui()
        ring = w.lamp_grid
        ring.count.animation.setCurrentTime(360)
        left = ring.goal.x()
        w.btn_checkin.click()
        ring.count.animation.setCurrentTime(180)
        middle = ring.goal.x()
        ring.count.animation.setCurrentTime(360)
        self.assertTrue(left < middle < ring.goal.x())
        self.assertEqual(ring.count.text(), "10")
        w.resize(914, 650)
        self.app.processEvents()
        self.assertLess(w.charge_panel.geometry().right(), w.hero.width())
        self.assertTrue(w.btn_checkin.isVisible())

    @patch("mac_checkin.reduced_motion", return_value=True)
    def test_no_transition_with_reduced_motion(self, _motion):
        w = self.win
        w.btn_checkin.click()
        w.btn_micro_plus.click()
        self.assertEqual(w.lamp_grid.fraction(), 1 / 30)
        self.assertEqual(w.charge_meter.fraction(), 1 / 5)
        self.assertEqual(w.days.direction, 0)
        w._change_selected_date(-1)
        self.assertFalse(w.btn_checkin.checked_today)
        self.assertFalse(w.btn_micro_undo.isEnabled())
        self.assertEqual(w.daily_charge.value, 0)

    @patch("mac_checkin.reduced_motion", return_value=False)
    def test_bulb_reverses_without_charge_or_date_leaks(self, _motion):
        w = self.win
        ring = w.lamp_grid
        for _ in range(5):
            w.btn_micro_plus.click()
        self.assertEqual(ring.brightness, 0)
        self.assertEqual(ring.total, 1)
        w.btn_checkin.click()
        self.assertEqual(ring.kind, "sparkle")
        ring.fade.setCurrentTime(390)
        self.assertAlmostEqual(ring.brightness, 0.5)
        w.btn_checkin.click()
        self.assertAlmostEqual(ring.brightness, 0.5)
        self.assertEqual(ring.effect.state(), ring.effect.State.Stopped)
        ring.fade.setCurrentTime(ring.fade.duration())
        self.assertEqual(ring.brightness, 0)
        w.btn_checkin.click()
        ring.fade.setCurrentTime(ring.fade.duration())
        self.assertEqual(ring.brightness, 1)
        before = self.db.get_lamp_stats(w.today_key)
        ring.click()
        self.assertEqual(ring.kind, "heart")
        self.assertEqual(before, self.db.get_lamp_stats(w.today_key))
        w._change_selected_date(-1)
        self.assertEqual(ring.brightness, 0)
        self.assertEqual(ring.effect.state(), ring.effect.State.Stopped)
        w._go_to_today()
        self.assertEqual(ring.brightness, 1)

    @patch("mac_checkin.reduced_motion", return_value=False)
    def test_milestone_bulb(self, _motion):
        w = self.win
        for i in range(1, 30):
            self.db.toggle_habit_checkin(w.calendar.selectedDate().addDays(-i).toString("yyyy-MM-dd"))
        w._refresh_lamp_ui()
        w.btn_checkin.click()
        ring = w.lamp_grid
        ring.fade.setCurrentTime(ring.fade.duration())
        self.assertEqual((ring.kind, ring.brightness, ring._current), ("orbit", 1, 0))
        with patch("mac_checkin.reduced_motion", return_value=True):
            w.btn_checkin.click()
            self.assertEqual(ring.brightness, 0)
            w.btn_checkin.click()
            self.assertEqual(ring.brightness, 1)
            self.assertEqual(ring.effect.state(), ring.effect.State.Stopped)

    def test_cards_and_next_sun(self):
        w = self.win
        self.assertEqual(w.tiles.count(), 3)
        self.assertIn("30", w.next_sun.text())
        w.btn_checkin.click()
        self.assertIn("29", w.next_sun.text())
        self.assertEqual(w.days.value, 1)
        w.resize(914, 650)
        self.app.processEvents()
        self.assertLess(w.habit_panel.geometry().right(), w.awards.x())
        self.assertLess(w.awards.geometry().right(), w.charge_panel.x())
        self.assertLessEqual(w.charge_panel.geometry().right(), w.hero.width())

    def test_focus_restore(self):
        w = self.win
        w.resize(914, 650)
        self.app.processEvents()
        self.assertGreater(w.backlog_scroll.height(), 40)
        for key, btn in w.focus_write_buttons.items():
            btn.click()
            QTest.qWait(10)
            self.assertEqual([k for k, p in w.panes.items() if p.isVisible()], [key])
            QTest.keyClick(self.app.focusWidget() or w, Qt.Key.Key_Escape)
            QTest.qWait(10)
            self.assertTrue(w.hero.isVisible())
            self.assertTrue(all(p.isVisible() and p.width() > 100 for p in w.panes.values()))
        w.toggle_sidebar()
        self.assertTrue(w.rail.isHidden())
        w.toggle_sidebar()
        self.assertTrue(w.rail.isVisible())

    def test_backlog_and_time(self):
        w = self.win
        w.input_backlog_add.setText("跨日")
        w.input_backlog_add.returnPressed.emit()
        w._change_selected_date(-1)
        item = self.db.get_backlog_items()[0]
        w._set_backlog_done(item["id"], True)
        w.btn_undo_backlog.click()
        self.assertEqual(self.db.get_backlog_items()[0]["text"], "跨日")
        w._adjust_focus_minutes(50)
        self.assertEqual(w.lbl_focus_summary.text(), "50m")
        w.btn_focus_undo.click()
        self.assertEqual(w.lbl_focus_summary.text(), "0m")

    def test_typography(self):
        w = self.win
        ui = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
        for editor in (
            w.txt_progress,
            w.txt_summary,
            w.txt_work_plans,
            w.txt_life_plans,
        ):
            font = editor.document().defaultFont()
            self.assertEqual(font.families()[0], ui.family())
            self.assertIn("PingFang SC", font.families())
            self.assertEqual(font.pointSizeF(), 14)
            self.assertEqual(font.weight(), QFont.Weight.Normal)
        for title in w.findChildren(QLabel, "PaneTitle"):
            self.assertEqual(title.font().weight(), QFont.Weight.DemiBold)
            self.assertEqual(title.font().pointSizeF(), 16)
        for font in (w.calendar.day_font, w.lbl_focus_summary.font()):
            self.assertEqual(font.featureValue(QFont.Tag("tnum")), 1)

    def test_sidebar_text(self):
        self.db.add_backlog_item("整理 2026 年度报告")
        self.win._refresh_backlog_ui()
        self.app.processEvents()
        label = self.win.backlog_list_host.findChild(QLabel, "Todo")
        self.assertEqual(label.font().pointSizeF(), 13)
        self.assertFalse(label.font().strikeOut())

    def test_pending_input_saved_on_hide(self):
        w = self.win
        w.txt_summary.setPlainText("未满 350ms")
        w.close()
        self.assertEqual(self.db.get_record(w.today_key)["summary"], "未满 350ms")
