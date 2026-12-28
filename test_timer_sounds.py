from array import array
from pathlib import Path
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pomodoro import PomodoroCard, TimerPreferences
from timer_sounds import AlertPlayer, SOUNDS, render_alert, repeat_count, sound_duration


def details(path):
    with wave.open(str(path), "rb") as audio:
        frames = audio.getnframes()
        data = array("h", audio.readframes(frames))
        return frames / audio.getframerate(), max(map(abs, data))


class TimerSoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @unittest.skipUnless(sys.platform == "darwin", "macOS sounds")
    def test_all_system_sounds(self):
        self.assertEqual(len(SOUNDS) - 1, 14)
        for name in filter(bool, SOUNDS.values()):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = Path("/System/Library/Sounds") / (name + ".aiff")
                output = render_alert(path, directory, 80, 6)
                original, peak = details(Path(directory) / "source.wav")
                duration, louder = details(output)
                source_seconds = sound_duration(name)
                self.assertAlmostEqual(source_seconds, original, places=5)
                count = repeat_count(6, source_seconds)
                self.assertAlmostEqual(duration, count * original + (count - 1) * 0.28, places=4)
                self.assertGreater(duration, original * 2)
                self.assertAlmostEqual(duration, 6, delta=1.3)
                self.assertGreater(louder, peak)
                self.assertLessEqual(louder, 30000)

    @unittest.skipUnless(sys.platform == "darwin", "macOS sounds")
    def test_glass_conversion_failure_and_stop_between_repeats(self):
        player = AlertPlayer(None)
        self.addCleanup(player.stop)
        states, starts = [], []
        player.playing.connect(states.append)
        player.process.started.connect(lambda: starts.append(player.process.arguments()))
        start = player.process.start

        def silent_start(*args):
            # Keep the QProcess lifecycle, including exit notifications, without audio.
            if args:
                start("/usr/bin/true", args[1])
            else:
                start()

        with patch.object(player.process, "start", silent_start), patch(
            "timer_sounds.render_alert", side_effect=OSError
        ):
            player.play("Glass", 100, 10)
            QTest.qWait(1800)
            self.assertEqual(states, [True, False])
            self.assertEqual(starts, [["-v", "1.0", "/System/Library/Sounds/Glass.aiff"]] * 5)
            player.play("Glass", 100, 0)
            QTest.qWait(150)
            self.assertEqual(len(starts), 6)
            player.play("Glass", 100, 10)
            player.process.waitForFinished(500)
            self.assertTrue(player.gap.isActive())
            self.assertTrue(player.active())
            player.stop()
            QTest.qWait(150)
            self.assertFalse(player.active())
            self.assertEqual(len(starts), 7)

    def test_next_round_controls_leave_chime_running_until_bell_clicked(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = QSettings(directory + "/settings.ini", QSettings.Format.IniFormat)
            settings.setValue("timer/seconds", 10)
            card = PomodoroCard(settings)
            with patch("pomodoro.sound_duration", return_value=1.650083):
                dlg = TimerPreferences(card)
                self.assertEqual(dlg.length.currentText(), "约 10 秒（5 次）")
                dlg.reject()
            with patch.object(card.player, "play") as chime, patch.object(card.player, "stop") as stop:
                card.toggle()
                card.deadline = 0
                card.tick()
                card.tick()
                card.action.click()
                card.reset_btn.click()
                card.group.button(0).click()
                chime.assert_called_once_with("Glass", 80, 10)
                stop.assert_not_called()
                with patch.object(card.player, "active", return_value=True):
                    card.bell.click()
                stop.assert_called_once()

    def test_mute_and_save_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            s = QSettings(directory + "/settings.ini", QSettings.Format.IniFormat)
            card = PomodoroCard(s)
            def choose(dlg):
                dlg.sounds.setCurrentIndex(dlg.sounds.findData(""))
                self.assertFalse(dlg.preview.isEnabled())
                dlg.sounds.setCurrentIndex(dlg.sounds.findData("Submarine"))
                dlg.volume.setValue(0)
                self.assertFalse(dlg.preview.isEnabled())
                dlg.volume.setValue(60)
                dlg.length.setCurrentIndex(dlg.length.findData(10))
                self.assertTrue(dlg.preview.isEnabled())
                with patch.object(dlg.player, "play") as play:
                    dlg.preview.click()
                    play.assert_called_once_with("Submarine", 60, 10)
                return dlg.DialogCode.Accepted
            with patch.object(TimerPreferences, "exec", choose):
                card.configure()
            restored = PomodoroCard(s)
            self.assertEqual((restored.sound, restored.volume, restored.seconds), ("Submarine", 60, 10))
            with patch.object(restored.player, "play") as play:
                restored.toggle()
                restored.deadline = 0
                restored.tick()
                play.assert_called_once_with("Submarine", 60, 10)
            restored.reset()

    def test_preview_cancel(self):
        with tempfile.TemporaryDirectory() as directory:
            s = QSettings(directory + "/settings.ini", QSettings.Format.IniFormat)
            card = PomodoroCard(s)
            dlg = TimerPreferences(card)
            dlg.show()
            with patch.object(dlg.player, "stop") as stop:
                dlg.reject()
                stop.assert_called_once()
            with patch("timer_sounds.render_alert") as render:
                card.player.play("", 80, 6)
                card.player.play("Glass", 0, 6)
                render.assert_not_called()
