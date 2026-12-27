"""Play macOS alerts locally. No change to device volume or system sound files."""
from array import array
from pathlib import Path
import subprocess
import tempfile
import wave

from PySide6.QtCore import QObject, QProcess, Signal

SOUNDS = {
    "玻璃 · Glass": "Glass", "清音 · Ping": "Ping", "轻敲 · Tink": "Tink",
    "水滴 · Pop": "Pop", "号角 · Hero": "Hero", "声呐 · Submarine": "Submarine",
    "电码 · Morse": "Morse", "风声 · Blow": "Blow", "瓶音 · Bottle": "Bottle",
    "低音 · Basso": "Basso", "节拍 · Funk": "Funk", "蛙鸣 · Frog": "Frog",
    "呼噜 · Purr": "Purr", "回声 · Sosumi": "Sosumi", "静音": "",
}
LENGTHS = (0, 3, 6, 10, 15)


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
    gap = int(rate * 0.28)
    count = max(1, round((seconds * rate + gap) / (frames + gap)))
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
        self.process.finished.connect(self._ended)
        self.process.errorOccurred.connect(self._ended)
        self.temp = None

    def _ended(self, *_):
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        self.playing.emit(False)

    def active(self):
        return self.process.state() != QProcess.ProcessState.NotRunning

    def stop(self):
        if self.active():
            self.process.kill()
            self.process.waitForFinished(500)

    def play(self, name, volume, seconds):
        self.stop()
        if not name or name not in SOUNDS.values() or volume <= 0:
            return
        source = Path("/System/Library/Sounds") / (name + ".aiff")
        self.temp = tempfile.TemporaryDirectory(prefix="lightflow-chime-")
        try:
            path = render_alert(source, self.temp.name, volume, seconds)
            args = [str(path)]
        except (OSError, subprocess.SubprocessError, wave.Error, EOFError):
            # Retain the system alert if a future macOS version changes audio formats.
            args = ["-v", str(volume / 100), str(source)]
        self.process.start("/usr/bin/afplay", args)
        self.playing.emit(self.active())
