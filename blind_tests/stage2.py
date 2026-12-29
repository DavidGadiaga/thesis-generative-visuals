"""Stage 2 of the artistic analysis: the controllers on real music, rendered by TouchDesigner.

Shared pieces of the repeatability check (checks/check_repeat.py), the renders (render_stage2.py)
and the blind comparisons:

  make_stream()  the controls a condition sends on a playlist, computed with the code of the
                 evaluations (same frames, same controller, same shared Smoother)
  plan()         which clips are used where (training songs only, fixed seed, every song once)
  Stage.render() TouchDesigner renders one version to a movie, frame by frame
  ffmpeg tools   audio added to a render, a blind pair assembled, frames read back for comparisons

Why renders and not live: live, TouchDesigner either skips frames (runs differ) or falls behind the
music. Rendered, every version gets exactly 60 frames per second of music, the timing of the original
patch (cook rate 60, Realtime off: the particle loop works per frame, the field per second, and the
look depends on their ratio), and two renders of the same rows are identical.

Each version is one file of rows (runs/stage2_play.tsv, read by touchdesigner/scripts/setup_playback.py): 1 s with
reset 1 (drift and rotation integrators at 0, particles back home, no trails), settle frames with
the first look and the field still (drift 0), then the clip (rec 1, recorded). Drift is ENGINE_DRIFT
(1.0, chosen on renders) in every condition during the clip: part of the visual engine, not of the
controllers. Engine (6-7 Dec): cook rate 60, Realtime off, renders at nominal speed (TIME_SCALE 1),
top of the speed range slowed to 3/4 in TouchDesigner (touchdesigner/scripts/speed_top.py).

Piano audio: data/stage2_audio/<clips>.wav, rendered from the MIDI (FluidR3 GM piano).
ffmpeg: from imageio-ffmpeg (pip install imageio-ffmpeg) or on the path. TouchDesigner writes Motion
JPEG .mov (its Non-Commercial licence does not write H.264); with_audio() makes the H.264 .mp4.
"""

import random
from dataclasses import replace
import time
from pathlib import Path

from controllers import B_V1, StatefulController
from controllers.agentic.agent import C_LAYERS, C_MEMORY, CreativeAgentController
from controllers.agentic.team import C_MULTI, C_MULTI_V11
from controllers.reactive import ReactiveController
from core import Smoother, VisualAction
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips, official_split

HERE = Path(__file__).resolve().parent.parent
AUDIO = HERE / "data" / "stage2_audio"
PLAY_FILE = HERE / "runs" / "stage2_play.tsv"     # read by TouchDesigner (play_exec)
PLAY_OUT = HERE / "runs" / "stage2_play_out.txt"  # the movie TouchDesigner writes
PLAY_LOG = HERE / "runs" / "play_log.tsv"         # written by TouchDesigner: run, frames, seconds, end
VIDEOS = Path.home() / "Videos" / "thesis_stage2" # outside OneDrive: the renders are large
CONTROLS = ("density", "speed", "turbulence", "palette", "deformation", "feedback", "drift")
FPS = 30.0                                        # the controllers' frames (as in the evaluations)
TD_FPS = 60                                       # TouchDesigner's frames: timing of the original patch
TIME_SCALE = 1.0                                  # TouchDesigner seconds per second of music (see rows_of)
ENGINE_DRIFT = 1.0                                # baseline drift of the visual engine, the same for every
                                                  # condition (chosen on renders, 6-7 Dec)
RESET_FRAMES = 60                                 # 1 s with reset 1
SETTLE_FRAMES = 600                               # 10 s with the first look, field still
SEED = 65                                   # fixes every clip choice and order on every machine

CONFIGS = {"C v1": C_MEMORY, "C-layers": C_LAYERS, "C-multi v1": C_MULTI, "C-multi v1.1": C_MULTI_V11}
CONDITIONS = ("A", "B v1", *CONFIGS)
COMPARISONS = (("A", "B v1"), ("B v1", "C v1"), ("C v1", "C-multi v1"), ("C-multi v1", "C-multi v1.1"))
MEMORY = ("C v1", "C-layers")               # stage 2b: with memory (C-memory = C v1) vs without


def make(name: str):
    if name == "A":
        return ReactiveController()
    if name == "B v1":
        return StatefulController(B_V1)
    if name in ("C-neural", "C-neural-LGBM"):    # imported here: it needs PyTorch and the final models of F68
        from controllers.agentic.perceptual import CNeuralController
        return CNeuralController(model="LightGBM" if name == "C-neural-LGBM" else "TemporalCNN")
    cfg = CONFIGS[name]
    return getattr(cfg, "controller", CreativeAgentController)(cfg)


def make_stream(playlist, seed: int, name: str, drift: float = ENGINE_DRIFT, keep: list = None):
    """(times, sent actions): exactly what the evaluations compute for this run (evaluate_c.run), with
    the engine's baseline drift (not a controller output: the controllers send the default 0.5).
    keep, if a list, receives the controller after the run (its decisions give the moves' times)."""
    frames, _, _ = frames_of(EmopiaSource(playlist, seed=seed))
    ctrl = make(name)
    ctrl.reset()
    if keep is not None:
        keep.append(ctrl)
    smoother, current, sent = Smoother(), VisualAction(), []
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
        sent.append(replace(current, drift=drift))
    return [f.t for f in frames], sent


def plan() -> dict:
    """Training songs only, fixed seed, no song used twice anywhere.
    repeat: one steady clip for the repeatability test.
    2a: for each comparison one steady clip per quadrant (25-45 s) + 4 X-vs-X catch pairs, shuffled.
    2b: 4 A-B-A training playlists, one per quadrant of A."""
    clips, songs = load_clips(), official_split()
    rng = random.Random(SEED)
    pool = {q: sorted(c.id for c in clips.values() if not c.conflict and songs.get(c.song) == "train"
                      and c.quadrant == q and 25 <= c.duration <= 45) for q in "1234"}
    for q in pool:
        rng.shuffle(pool[q])
    used = set()

    def take(q):
        for i, c in enumerate(pool[q]):
            if clips[c].song not in used:
                used.add(clips[c].song)
                return pool[q].pop(i)
        raise RuntimeError(f"no clip left for quadrant {q}")

    repeat = take("1")
    pairs = []
    for x, y in COMPARISONS:
        for q in "1234":
            pairs.append({"comparison": f"{x} vs {y}", "clips": [take(q)], "conds": [x, y]})
    for q, c in zip("1234", rng.sample(CONDITIONS[:2] + ("C v1", "C-multi v1", "C-multi v1.1"), 4)):
        pairs.append({"comparison": "catch", "clips": [take(q)], "conds": [c, c]})
    rng.shuffle(pairs)
    for i, p in enumerate(pairs):
        rng.shuffle(p["conds"])                      # which version is played first
        p.update(stage="2a", pair=i + 1, seed=6500 + i)

    aba = []
    by_q = {q: sorted((c for c in clips.values() if not c.conflict and songs.get(c.song) == "train"
                       and c.quadrant == q and 20 <= c.duration <= 45), key=lambda c: c.id) for q in "1234"}
    for i, qa in enumerate(rng.sample("1234", 4)):
        qb = rng.choice([q for q in "1234" if q != qa])
        a1 = rng.choice([c for c in by_q[qa] if c.song not in used]); used.add(a1.song)
        b = rng.choice([c for c in by_q[qb] if c.song not in used]); used.add(b.song)
        a2 = rng.choice([c for c in by_q[qa] if c.song not in used]); used.add(a2.song)
        conds = list(MEMORY)
        rng.shuffle(conds)
        aba.append({"stage": "2b", "pair": i + 1, "comparison": f"{MEMORY[0]} vs {MEMORY[1]}",
                    "clips": [a1.id, b.id, a2.id], "conds": conds, "seed": 6600 + i})
    return {"repeat": {"clips": [repeat], "seed": 6400}, "2a": pairs, "2b": aba}


def audio_path(playlist) -> Path:
    return AUDIO / ("+".join(playlist) + ".wav")


class DryOut:
    """No TouchDesigner: same calls, nothing sent (tests)."""
    def message(self, address, value):
        pass


class OSCOut:
    def __init__(self, host="127.0.0.1", port=7000):
        from pythonosc.udp_client import SimpleUDPClient      # needs python-osc, only for real runs
        self.client = SimpleUDPClient(host, port)

    def message(self, address, value):
        self.client.send_message(address, float(value))


def rows_of(stream, scale: float = TIME_SCALE, settle_frames: int = SETTLE_FRAMES) -> list:
    """The rows TouchDesigner plays, one per frame: reset, settle (first look, drift 0), then the clip
    (rec 1). The clip has TD_FPS * scale rows per second of music, interpolated linearly from the
    controllers' 30 fps values (smooth: the shared Smoother runs before). scale 1: the piece at its
    nominal speed (60 TouchDesigner frames per second of music); scale 0.5: half speed, as the 22 Oct
    patch ran live on this computer (cook rate 60, Realtime off, about 30 frames computed per second).
    The movie is then played at TD_FPS * scale frames per second (with_audio), in time with the music."""
    values = [[getattr(look, c) for c in CONTROLS] for look in stream]
    still = values[0][:-1] + [0.0]
    rows = [still + [1.0, 0.0]] * RESET_FRAMES + [still + [0.0, 0.0]] * settle_frames
    rate = TD_FPS * scale
    for j in range(int(round(len(values) * rate / FPS))):
        x = j * FPS / rate
        k = min(int(x), len(values) - 1)
        nxt, u = values[min(k + 1, len(values) - 1)], x - k
        rows.append([a + u * (b - a) for a, b in zip(values[k], nxt)] + [0.0, 1.0])
    return [[min(max(x, 0.0), 1.0) for x in r] for r in rows]


class Stage:
    def __init__(self, out):
        self.out = out
        self.loads = 0
        for address in ("/start", "/load"):     # the channels must exist (at 0) before their first
            self.out.message(address, 0.0)      # real value, or TouchDesigner sees no change
        time.sleep(0.2)

    def render(self, stream, movie: Path, run: int, timeout: float | None = None,
               scale: float = TIME_SCALE, settle_frames: int = SETTLE_FRAMES) -> tuple:
        """TouchDesigner plays the rows of `stream` frame by frame and records the clip to `movie`.
        Returns (frames played, seconds) from TouchDesigner's own log."""
        rows = rows_of(stream, scale, settle_frames)
        movie.parent.mkdir(parents=True, exist_ok=True)
        PLAY_FILE.parent.mkdir(exist_ok=True)
        with open(PLAY_FILE, "w", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(CONTROLS + ("reset", "rec")) + "\n")
            f.writelines("\t".join(f"{x:.6f}" for x in r) + "\n" for r in rows)
        PLAY_OUT.write_text(movie.as_posix(), encoding="utf-8")
        before = len(PLAY_LOG.read_text(encoding="utf-8").splitlines()) if PLAY_LOG.exists() else 0
        self.loads += 1
        self.out.message("/load", self.loads)
        time.sleep(0.5)                                          # TouchDesigner reads the files
        self.out.message("/start", run)
        t0, limit = time.time(), timeout or (len(rows) / 8.0 + 60)
        while time.time() - t0 < limit:
            time.sleep(0.5)
            lines = PLAY_LOG.read_text(encoding="utf-8").splitlines() if PLAY_LOG.exists() else []
            for line in lines[before:]:
                r, frames, secs, how = line.split("\t")
                if int(r) == run:
                    if how != "done":
                        raise RuntimeError(f"render {run} ended as '{how}'")
                    for _ in range(20):                          # the movie is closed after the end
                        if movie.exists() and movie.stat().st_size > 0:
                            return int(frames), float(secs)
                        time.sleep(0.5)
                    raise RuntimeError(f"render {run}: TouchDesigner played {frames} frames but wrote no "
                                       f"movie ({movie}). Check rec_out in TouchDesigner (codec, errors).")
        self.out.message("/start", 0.0)
        raise TimeoutError(f"render {run}: no end from TouchDesigner after {limit:.0f} s")


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        import shutil
        exe = shutil.which("ffmpeg")
        if exe is None:
            raise RuntimeError("ffmpeg not found: pip install imageio-ffmpeg")
        return exe


def run_ffmpeg(*args) -> None:
    import subprocess
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", *map(str, args)], check=True)


def with_audio(movie: Path, wav: Path, out: Path, scale: float = TIME_SCALE) -> None:
    """The render with its piano audio (audio starts with the first recorded frame); the frames are
    played at TD_FPS * scale per second, so the clip lasts as long as the music."""
    fps = TD_FPS * scale
    run_ffmpeg("-i", movie, "-i", wav, "-map", "0:v", "-map", "1:a", "-vf", f"setpts=N/({fps:g}*TB)",
               "-r", f"{fps:g}", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "192k", "-shortest", out)


def to_mp4(movie: Path, out: Path, scale: float = TIME_SCALE) -> None:
    """The render without audio, as H.264, played at TD_FPS * scale frames per second."""
    fps = TD_FPS * scale
    run_ffmpeg("-i", movie, "-vf", f"setpts=N/({fps:g}*TB)", "-r", f"{fps:g}", "-c:v", "libx264",
               "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", out)


def video_size(movie: Path) -> tuple:
    """(width, height) of a movie, read from ffmpeg's description of its first video stream."""
    import re
    import subprocess
    info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(movie)], capture_output=True, text=True).stderr
    m = re.search(r"Video:.*?, (\d{2,5})x(\d{2,5})", info)
    if m is None:
        raise RuntimeError(f"no video size in {movie}")
    return int(m.group(1)), int(m.group(2))


def make_pair(first: Path, second: Path, wav: Path, seconds: float, out: Path, gap: float = 2.0,
              scale: float = TIME_SCALE) -> None:
    """One blind pair: the first version with its piano, `gap` s of black and silence, the second
    version with the same piano. `seconds` = length of the clip (the music)."""
    fps = TD_FPS * scale
    w, h = video_size(first)
    graph = (f"[0:v]setpts=N/({fps:g}*TB),format=yuv420p[v0];"
             f"[1:a]atrim=end={seconds:.4f},asetpts=N/SR/TB,aresample=44100[a0];"
             f"color=c=black:s={w}x{h}:r={fps:g}:d={gap:g},format=yuv420p[vb];"
             f"anullsrc=r=44100:cl=mono,atrim=end={gap:g}[ab];"
             f"[2:v]setpts=N/({fps:g}*TB),format=yuv420p[v1];"
             f"[3:a]atrim=end={seconds:.4f},asetpts=N/SR/TB,aresample=44100[a1];"
             f"[v0][a0][vb][ab][v1][a1]concat=n=3:v=1:a=1[v][a]")
    run_ffmpeg("-i", first, "-i", wav, "-i", second, "-i", wav, "-filter_complex", graph,
               "-map", "[v]", "-map", "[a]", "-r", f"{fps:g}", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ac", "1", out)


def read_frames(movie: Path, width: int = 180, height: int = 320):
    """Every frame of a movie, scaled down, RGB as floats 0-1, for comparisons."""
    import subprocess
    import numpy as np
    raw = subprocess.run([ffmpeg_exe(), "-loglevel", "error", "-i", str(movie), "-vf",
                          f"scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, height, width, 3).astype(np.float32) / 255


if __name__ == "__main__":
    p = plan()
    print("repeat:", p["repeat"])
    for x in p["2a"] + p["2b"]:
        print(x["stage"], x["pair"], x["comparison"], x["conds"], x["clips"], x["seed"])
    missing = [pl for pl in [p["repeat"]["clips"]] + [x["clips"] for x in p["2a"] + p["2b"]]
               if not audio_path(pl).exists()]
    print(f"audio files missing: {len(missing)}")
