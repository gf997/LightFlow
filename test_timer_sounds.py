from array import array
from pathlib import Path
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from pomodoro import PomodoroCard, TimerPreferences
from timer_sounds import SOUNDS, render_alert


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
                self.assertGreater(duration, original * 2)
                self.assertAlmostEqual(duration, 6, delta=1.3)
                self.assertGreater(louder, peak)
                self.assertLessEqual(louder, 30000)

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
