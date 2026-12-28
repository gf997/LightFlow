"""Play macOS alerts locally. No change to device volume or system sound files."""
from array import array
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile
import wave
from xml.etree import ElementTree

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

SOUNDS = {
    "玻璃 · Glass": "Glass", "清音 · Ping": "Ping", "轻敲 · Tink": "Tink",
    "水滴 · Pop": "Pop", "号角 · Hero": "Hero", "声呐 · Submarine": "Submarine",
    "电码 · Morse": "Morse", "风声 · Blow": "Blow", "瓶音 · Bottle": "Bottle",
    "低音 · Basso": "Basso", "节拍 · Funk": "Funk", "蛙鸣 · Frog": "Frog",
    "呼噜 · Purr": "Purr", "回声 · Sosumi": "Sosumi", "静音": "",
}
LENGTHS = (0, 3, 6, 10, 15)
GAP_MS = 280


def repeat_count(seconds, duration):
    gap = GAP_MS / 1000
    return max(1, round((seconds + gap) / (duration + gap)))


@lru_cache(maxsize=len(SOUNDS))
def sound_duration(name):
    """Read the original length independently of the WAV converter."""
    if not name or name not in SOUNDS.values():
        return None
    source = Path("/System/Library/Sounds") / (name + ".aiff")
    try:
        result = subprocess.run(["/usr/bin/afinfo", "-x", str(source)], check=True,
                                timeout=0.5, capture_output=True)
        duration = float(ElementTree.fromstring(result.stdout).findtext(".//{*}duration", "0"))
        if 0 < duration < 60:
            return duration
    except (OSError, subprocess.SubprocessError, ElementTree.ParseError, ValueError):
        pass
    return None


def render_alert(source, folder, volume, seconds):
    """Repeat whole sounds with short gaps, avoiding both clipping and cut-off tails."""
    raw = Path(folder) / "source.wav"
    output = Path(folder) / "alert.wav"
    subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16", str(source), str(raw)],
                   check=True, timeout=2, capture_output=True)
    with wave.open(str(raw), "rb") as audio:
        channels, width, rate, frames, _, _ = audio.getparams()
        if width != 2 or not frames:
            raise wave.Error("Invalid sound data")
        samples = array("h", audio.readframes(frames))
    peak = max(map(abs, samples))
    gain = min(4.0, 30000 / max(1, peak)) * max(0, min(volume, 100)) / 100
    clip = array("h", (round(sample * gain) for sample in samples)).tobytes()
    gap = round(rate * GAP_MS / 1000)
    count = repeat_count(seconds, frames / rate)
    silence = bytes(gap * channels * width)
    with wave.open(str(output), "wb") as out:
        out.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        out.writeframes(silence.join([clip] * count))
    return output


class AlertPlayer(QObject):
    playing = Signal(bool)

    def __init__(self, parent):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._error)
        self.gap = QTimer(self)
        self.gap.setSingleShot(True)
        self.gap.timeout.connect(self._replay)
        self.repeats = 0
        self.temp = None

    def _replay(self):
        self.process.start()

    def _error(self, error):
        # A killed process also emits finished. FailedToStart does not.
        if error == QProcess.ProcessError.FailedToStart:
            self._ended()

    def _finished(self, code, status):
        if code == 0 and status == QProcess.ExitStatus.NormalExit and self.repeats:
            self.repeats -= 1
            self.gap.start(GAP_MS)
        else:
            self._ended()

    def _ended(self):
        self.repeats = 0
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        self.playing.emit(False)

    def active(self):
        return self.gap.isActive() or self.process.state() != QProcess.ProcessState.NotRunning

    def stop(self):
        self.repeats = 0
        if self.gap.isActive():
            self.gap.stop()
            self._ended()
        elif self.active():
            self.process.kill()
            self.process.waitForFinished(500)

    def play(self, name, volume, seconds):
        self.stop()
        if not name or name not in SOUNDS.values() or volume <= 0:
            return
        source = Path("/System/Library/Sounds") / (name + ".aiff")
        try:
            self.temp = tempfile.TemporaryDirectory(prefix="lightflow-chime-")
            path = render_alert(source, self.temp.name, volume, seconds)
            args = [str(path)]
        except (OSError, subprocess.SubprocessError, wave.Error, EOFError):
            # Play complete originals if conversion fails. Estimate only if afinfo also failed.
            self.repeats = repeat_count(seconds, sound_duration(name) or 1.5) - 1
            args = ["-v", str(volume / 100), str(source)]
        self.process.start("/usr/bin/afplay", args)
        self.playing.emit(self.active())
