"""Piano audio of EMOPIA clips and playlists, for the live stage 2 and the videos.

    python -m blind_tests.render_audio                 # every playlist of stage2.plan() -> data/stage2_audio/
    python -m blind_tests.render_audio Q1_x_0 Q3_y_1   # one playlist

Needs the fluidsynth program and a General MIDI soundfont (FluidR3_GM.sf2; on Linux
apt install fluidsynth fluid-soundfont-gm). Each clip is rendered from its MIDI, cut where the
controllers' source cuts it (notes starting after the clip duration are ignored there too) with a
0.4 s fade, and placed at the clip's start on the playlist timeline (the same timeline as
EmopiaSource). Mono, 32 kHz, 16 bit; one fixed gain for every file (no per-file normalisation, so
loudness differences between clips are kept).
"""

import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

from blind_tests import stage2
from sources.emopia import DEFAULT_ROOT, load_clips

RATE = 32000
GAIN = 1.5                                   # fluidsynth master gain: loudest file of the plan peaks near 0.9
FADE = 0.4                                   # s after the clip end
SOUNDFONT = Path("/usr/share/sounds/sf2/FluidR3_GM.sf2")


def midi_path(clip_id: str) -> Path:
    return Path(DEFAULT_ROOT) / "midis" / f"{clip_id}.mid"


def render_clip(clip_id: str, duration: float) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "c.wav"
        subprocess.run(["fluidsynth", "-ni", "-g", str(GAIN), "-r", str(RATE), "-F", str(wav),
                        str(SOUNDFONT), str(midi_path(clip_id))], check=True, capture_output=True)
        with wave.open(str(wav)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
            x = x.reshape(-1, w.getnchannels()).mean(axis=1)
    n_end, n_fade = int(duration * RATE), int(FADE * RATE)
    x = np.pad(x, (0, max(0, n_end + n_fade - len(x))))[: n_end + n_fade]
    x[n_end:] *= np.linspace(1.0, 0.0, n_fade)
    return x


def render_playlist(playlist, out: Path) -> float:
    clips = load_clips()
    total = sum(clips[c].duration for c in playlist)
    y = np.zeros(int((total + FADE) * RATE) + 1, dtype=np.float32)
    start = 0.0
    for c in playlist:
        x = render_clip(c, clips[c].duration)
        i = int(round(start * RATE))
        y[i:i + len(x)] += x[: len(y) - i]
        start += clips[c].duration
    peak = float(np.abs(y).max())
    if peak > 0.99:
        y *= 0.99 / peak
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((y * 32767).astype(np.int16).tobytes())
    return peak


if __name__ == "__main__":
    if len(sys.argv) > 1:
        lists = [sys.argv[1:]]
    else:
        p = stage2.plan()
        lists = [p["repeat"]["clips"]] + [x["clips"] for x in p["2a"] + p["2b"]]
    for pl in lists:
        out = stage2.audio_path(pl)
        peak = render_playlist(pl, out)
        print(f"{out.name}: peak {peak:.2f}")
