import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from cosmic_widget import CosmicBadgeWidget, level_ink
from database import COSMIC_LEVELS, PetFlowDB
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

    def test_daily_level_colors_track_and_details(self):
        w = self.win
        for tier in COSMIC_LEVELS:
            level = tier["level"]
            w._set_focus_minutes(tier["min_minutes"])
            self.assertIn(tier["name"], w.lbl_focus_level.text())
            self.assertIn(level_ink(level), w.lbl_focus_level.styleSheet())
            self.assertIn(level_ink(level), w.focus_progress.styleSheet())
            self.assertEqual(w.focus_track._current_level, level)
        self.assertEqual(w.focus_progress.value(), 100)
        w._change_selected_date(-1)
        w.focus_period_buttons["total"].click()
        self.assertEqual(w.focus_track._current_level, 0)
        w._set_focus_minutes(224)
        self.assertEqual(w.focus_track._current_level, 4)
        QTest.mouseClick(w.focus_track, Qt.MouseButton.LeftButton)
        popup = self.app.activePopupWidget()
        self.assertIsNotNone(popup)
        try:
            self.assertEqual(len(popup.findChildren(CosmicBadgeWidget)), 8)
            labels = [item.text() for item in popup.findChildren(QLabel)]
            self.assertEqual(labels.count("当前"), 1)
            self.assertEqual(labels.count("已解锁"), 3)
            self.assertEqual(labels.count("未解锁"), 4)
        finally:
            popup.close()
        w.btn_focus_undo.click()
        self.assertEqual(w.focus_track._current_level, 0)

    @patch("pomodoro.AlertPlayer.play")
    @patch("pomodoro.monotonic")
    def test_clock_pause_reset_and_no_drift(self, now, chime):
        clock = self.win.pomodoro
        now.return_value = 10
        self.assertEqual(clock.clock.text(), "25:00")
        clock.action.click()
        now.return_value += 62.75
        clock.tick()
        self.assertEqual(clock.clock.text(), "23:58")
        clock.action.click()
        now.return_value += 3400
        clock.tick()
        self.assertEqual(clock.clock.text(), "23:58")
        clock.action.click()
        now.return_value += 2
        clock.tick()
        self.assertEqual(clock.clock.text(), "23:56")
        clock.reset_btn.click()
        self.assertFalse(clock.timer.isActive())
        self.assertEqual(clock.clock.text(), "25:00")
        self.assertEqual(self.db.get_record(self.win.today_key)["focus_minutes"], 0)
        chime.assert_not_called()

    @patch("pomodoro.AlertPlayer.play")
    @patch("pomodoro.monotonic")
    def test_four_rounds_auto_breaks_and_undo(self, now, chime):
        clock = self.win.pomodoro
        now.return_value = 0
        self.win._adjust_focus_minutes(8)
        for i in range(1, 5):
            clock.action.click()
            now.return_value += 1500
            clock.tick()
            clock.tick()
            self.assertEqual(clock.clock.text(), "15:00" if i == 4 else "05:00")
            self.assertTrue(clock.timer.isActive())
            now.return_value += 900
            clock.tick()
            self.assertFalse(clock.timer.isActive())
            self.assertEqual(clock.mode, 0)
            self.assertEqual(self.db.get_record(self.win.today_key)["focus_minutes"], 8 + i * 25)
        self.assertEqual(chime.call_count, 8)
        self.win.btn_focus_undo.click()
        self.assertEqual(self.db.get_record(self.win.today_key)["focus_minutes"], 83)

    @patch("pomodoro.AlertPlayer.play")
    def test_timer_and_history_edits(self, chime):
        w = self.win
        t = w.pomodoro
        t.toggle()
        w._change_selected_date(-1)
        past = w.selected_date
        w.txt_summary.setPlainText("历史笔记")
        t.deadline = 0
        t.tick()
        w._go_to_today()
        self.assertEqual(self.db.get_record(past)["summary"], "历史笔记")
        self.assertEqual(self.db.get_record(past)["focus_minutes"], 0)
        self.assertEqual(self.db.get_record(w.today_key)["focus_minutes"], 25)
        self.assertEqual(w.lbl_focus_summary.text(), "25m")

    @patch("pomodoro.AlertPlayer.play")
    def test_timer_custom_and_relaunch(self, chime):
        from pomodoro import PomodoroCard, TimerPreferences
        def edit(dlg):
            dlg.inputs[0].setValue(48)
            dlg.inputs[2].setValue(19)
            dlg.sounds.setCurrentIndex(dlg.sounds.findData(""))
            return dlg.DialogCode.Accepted
        t = self.win.pomodoro
        with patch.object(TimerPreferences, "exec", edit):
            t.bell.click()
        self.assertEqual(t.clock.text(), "48:00")
        t.group.button(2).click()
        self.assertEqual(t.clock.text(), "19:00")
        t.group.button(0).click()
        t.action.click()
        t.deadline -= 93
        t.save_on_quit()
        other = PomodoroCard(self.settings)
        self.assertEqual(other.clock.text(), "46:27")
        self.assertFalse(other.timer.isActive())
        self.assertEqual(other.sound, "")
        other.toggle()
        other.deadline = 0
        other.tick()
        self.assertEqual(other.mode, 1)
        other.deleteLater()

    @patch("pomodoro.AlertPlayer.play")
    def test_timer_midnight_and_paused_switch(self, chime):
        w = self.win
        t = w.pomodoro
        t.toggle()
        t.toggle()
        from PySide6.QtWidgets import QMessageBox
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.No):
            t.group.button(1).click()
            self.assertEqual(t.group.checkedId(), 0)
            self.assertTrue(t.started)
        t.toggle()
        t.deadline = 0
        with patch('pomodoro.date') as day:
            day.today.return_value.isoformat.return_value = '2030-01-01'
            t.tick()
        self.assertEqual(self.db.get_record('2030-01-01')['focus_minutes'], 25)
        self.assertEqual(self.db.get_record(w.today_key)['focus_minutes'], 0)

    def test_native_window_title_only(self):
        self.win.resize(1400, 850)
        self.app.processEvents()
        self.assertEqual(self.win.windowTitle(), "LightFlow")
        self.assertFalse(any(label.text() == "LightFlow" for label in self.win.bar.findChildren(QLabel)))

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

    def plan(self, title, kind="work"):
        board = self.win.board
        field = board.columns[kind].add
        field.setFocus()
        field.setText(title)
        QTest.keyClick(field, Qt.Key.Key_Return)
        return board.groups[board.plans[kind][-1]["id"]]

    def test_daily_edit_and_restore(self):
        w = self.win
        board = w.board
        one, two, life = self.plan("一"), self.plan("二"), self.plan("三", "life")
        one.pin.click()
        board.append(one.key, "写作")
        board.append(life.key, "读书")
        board.append("", "临时会议")
        board.quick.setText("未提交")
        two.plus.click()
        two.input.setText("行内草稿")
        w.txt_summary.setPlainText("完成")
        w._change_selected_date(-1)
        self.assertTrue(w.history_banner.isVisible())
        self.assertEqual(w.txt_summary.toPlainText(), "")
        self.assertEqual(board.quick.text(), "")
        self.assertEqual(board.target(), "")
        board.append("", "昨日")
        w._go_to_today()
        self.assertEqual(board.target(), one.key)
        self.assertEqual(board.groups[two.key].input.text(), "行内草稿")
        self.assertEqual(board.quick.text(), "未提交")
        self.assertEqual([x["text"] for x in board.plans["work"]], ["一", "二"])
        self.assertEqual(board.plans["life"][0]["text"], "三")
        self.assertEqual(w.txt_summary.toPlainText(), "完成")
        self.assertTrue(w.board.other[0]["time"])
        export = self.db.build_all_records_txt()
        self.assertIn("1. 三\n      - ", export)
        self.assertIn("写作", export)
        self.assertIn("读书", export)
        self.assertEqual([e["text"] for e in board.other], ["临时会议"])
        board.groups[""].timeline.layout().itemAt(0).widget().remove()
        self.assertTrue(board.groups[""].isHidden())

    def test_inline_auto_save_and_fold(self):
        w, b = self.win, self.win.board
        g = self.plan("整理")
        g.title.setFocus()
        QTest.keyClick(g.title, Qt.Key.Key_End)
        QTest.keyClick(g.title, Qt.Key.Key_Tab)
        self.assertTrue(g.input.hasFocus())
        g.input.setText("整理资料")
        QTest.keyClick(g.input, Qt.Key.Key_Return)
        self.assertEqual(b.target(), g.key)
        self.assertRegex(g.logs[0]["time"], r"^\d{2}:\d{2}$")
        self.assertTrue(g.logs[0]["createdAt"])
        QTest.keyClick(g.title, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertTrue(g.input.hasFocus())
        QTest.keyClick(g.input, Qt.Key.Key_Escape)
        for i in range(3):
            b.append(g.key, str(i))
        QTest.qWait(40)
        self.assertTrue(g.count.isVisible())
        g.count.click()
        self.assertTrue(g.timeline.isHidden())
        b.quick.setText("追加")
        QTest.keyClick(b.quick, Qt.Key.Key_Return)
        self.assertTrue(g.timeline.isVisible())
        g.check.click()
        g.title.setPlainText("已整理")
        row = g.timeline.layout().itemAt(0).widget()
        row.editor.setPlainText("修改")
        QTest.qWait(430)
        task = self.db.get_record(w.today_key)["work_plans"][0]
        self.assertEqual(task["text"], "已整理")
        self.assertTrue(task["done"])
        self.assertEqual(task["logs"][0]["content"], "修改")
        row.remove()
        b.remove(g)
        self.assertEqual(len(b.other), 4)
        self.assertEqual(b.target(), "")
        self.assertEqual(self.db.get_record(w.today_key)["work_plans"], [])

    def test_quick_menu(self):
        b = self.win.board
        work, life = self.plan("工作"), self.plan("生活", "life")
        work.pin.click()
        self.win.focus_quick()
        b.quick.setText("完成✅🌏")
        QTest.keyClicks(b.quick, "#")
        QTest.qWait(20)
        self.assertTrue(b.popup.isVisible())
        QTest.keyClick(b.popup, Qt.Key.Key_Down)
        QTest.keyClick(b.popup, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(b.target(), life.key)
        self.assertEqual(b.quick.text(), "完成✅🌏")
        QTest.keyClick(b.quick, Qt.Key.Key_Return)
        self.assertEqual(life.logs[0]["content"], "完成✅🌏")
        self.assertFalse(work.logs)
        b.choose("")
        b.quick.setText("其他")
        b.send.click()
        self.assertEqual(b.other[0]["text"], "其他")

    def test_scroll_in_card(self):
        w, b = self.win, self.win.board
        w.resize(914, 650)
        QTest.qWait(30)
        self.assertEqual(set(w.panes), {"work", "life", "summary"})
        for split, target in [(w.columns_split, .59), (w.right_split, .47)]:
            sizes = split.sizes()
            self.assertAlmostEqual(sizes[0]/sum(sizes), target, delta=.025)
        start = b.footer.geometry()
        for k in ("work", "life"):
            g = self.plan("较长的计划标题" * 3, k)
            for i in range(12):
                b.append(g.key, "进展内容" * 6)
            QTest.qWait(90)
            col = b.columns[k]
            self.assertEqual(col.horizontalScrollBar().maximum(), 0)
            self.assertGreater(col.verticalScrollBar().value(), 0)
            row = g.timeline.layout().itemAt(11).widget()
            self.assertLessEqual(row.mapTo(col.viewport(), row.rect().bottomLeft()).y(), col.viewport().height())
            self.assertEqual(b.footer.geometry(), start)
        self.assertEqual(w.height(), 650)

    def test_sync_while_typing(self):
        w = self.win
        group = self.plan("报告")
        w.board.append(group.key, "初稿")
        group.title.setPlainText("年度报告")
        self.assertTrue(w.autosave_timer.isActive())
        w._on_sync_succeeded({"data":{"daily_records":[{
            "date_key": w.today_key, "progress_updated_at":"2099-01-01T11:00:00Z",
            "progress_entries":[{"id":"mobile","time":"12:20","text":"外出"}],
        }]}}, False)
        self.assertEqual(w.board.other[0]["text"], "外出")
        rec = self.db.get_record(w.today_key)
        task = rec["work_plans"][0]
        self.assertEqual(task["text"], "年度报告")
        self.assertEqual(task["logs"][0]["content"], "初稿")
        old_client = {"daily_records":[{"date_key": w.today_key, "work_plans":["年度报告"],
                                        "plans_updated_at":"2099-01-02T12:00:00Z"}]}
        self.db.merge_sync_payload(old_client)
        self.assertEqual(self.db.get_record(w.today_key)["work_plans"][0]["logs"], task["logs"])
        self.assertFalse(self.db.merge_sync_payload(old_client))

    def test_add_tab_and_blur(self):
        b = self.win.board
        field = b.columns["work"].add
        field.setFocus()
        QTest.keyClicks(field, "hello")
        QTest.keyClick(field, Qt.Key.Key_Tab)
        task = b.plans["work"][0]
        self.assertTrue(b.groups[task["id"]].input.hasFocus())
        field.setFocus()
        QTest.keyClicks(field, "next")
        b.quick.setFocus()
        self.assertEqual(len(b.plans["work"]), 2)
        self.assertTrue(b.quick.hasFocus())

    def test_legacy_progress_readonly(self):
        w = self.win
        self.db.save_record(w.today_key, {"progress": "旧记录"})
        self.db.conn.execute("""UPDATE daily_records SET progress_entries='[]', work_plans='["工作"]'
                                WHERE date_key=?""", (w.today_key,))
        self.db.conn.commit()
        w.load_date_view(w.today_key)
        old = self.db.conn.total_changes
        self.assertEqual(w.board.other[0]["text"], "旧记录")
        self.assertEqual(w.board.plans["work"][0]["text"], "工作")
        w._change_selected_date(-1)
        w._go_to_today()
        self.assertEqual(self.db.conn.total_changes, old)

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
        self.assertIn("30", w.achievements.toolTip())
        w.btn_checkin.click()
        self.assertIn("29", w.achievements.toolTip())
        self.assertEqual(w.days.value, 1)
        w.resize(914, 650)
        self.app.processEvents()
        self.assertLess(w.habit_panel.geometry().right(), w.pomodoro.x())
        self.assertLess(w.pomodoro.geometry().right(), w.charge_panel.x())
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
            w.txt_summary,
            self.plan("工作").title,
            self.plan("生活", "life").title,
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
