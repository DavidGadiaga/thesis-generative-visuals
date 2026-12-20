"""C-neural, step 1: what the viewer sees, measured on the rendered frames (perceptual qualities).

Nine qualities, chosen 11 Dec and checked by eye on strips (12 Dec). Static ones are measured on each frame, time ones on
the sequence. Frames are a square crop around the sphere, scaled to SIZE x SIZE, values in [0, 1].

  light and matter
  brightness   mean luma (Rec. 709)
  density      share of the sphere's disk that is lit: thin and ghostly -> full, solid body
  colour
  warmth       mean (R - B) over the lit pixels: warm (+) vs cool (-). The palette moves on one line
               (blue, neutral, orange), so the amount of colour is |warmth| (a separate 'colour'
               measure, mean (max - min) of RGB, had rank correlation 1.00 with |warmth|: dropped)
  form
  folds        mean luma gradient over the lit pixels: folds and fine structure. Not divided by the
               mean lit luma (that over-corrected: bright, crumpled frames read flat); as it is, rank
               correlation +0.10 with brightness, -0.13 with density. Known limit: large patches with
               sharp edges (the reset shell at t = 0) read as folded
  opening      gathered vs wide: how far the light expands, in every direction. White light only (min of
               RGB: the halo is coloured), thin lines removed (grey opening, ~size/32), then for each of
               16 directions the radius holding half of that light; the 25th percentile over the
               directions, so light reaching the edge on one side only stays closed. 0 = gathered at
               the centre, ~0.8 = spread to the edge all round. Known limit: a bright core with a
               thin ring on the edge reads too open.
  depth        variation of the blurred luma inside the disk (std / mean): layers of light and dark,
               a dark core inside a bright shell (a 2-D stand-in for depth, to be checked by eye)
  time
  motion       mean |luma(t) - luma(t - 0.5 s)|: how much the image changes, how fast
  jerk         mean |step(t) - step(t - 1)| / mean step, step = change over one frame: rhythm of
               change, steady speed (low) vs surges, light speeding up and slowing down (high). The
               engine changes smoothly, so true jumps are rare: what this sees is acceleration
  evolution    mean |coarse luma(t) - coarse luma(t - 5 s)|: how much the form changes over 5 s (the
               slow life of the piece, drift), blind to fine flow
All are plain image statistics (no learned part): they can be computed for any render.
"""

import subprocess

import cv2
import numpy as np

SIZE = 160
LIT = 0.10
W709 = np.array([0.2126, 0.7152, 0.0722], np.float32)
STATIC = ("brightness", "density", "warmth", "folds", "opening", "depth")
N_DIR = 16
TIME = ("motion", "jerk", "evolution")


def read_video(path, fps: float, size: int, start: float = 0.0, duration: float | None = None, ffmpeg="ffmpeg"):
    """Yields uint8 RGB frames (size x size) of the whole picture, scaled (no crop)."""
    cmd = [ffmpeg, "-v", "error", "-ss", f"{start:g}", "-i", str(path)]
    if duration:
        cmd += ["-t", f"{duration:g}"]
    cmd += ["-vf", f"fps={fps:g},scale={size}:{size}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = size * size * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(size, size, 3)
    p.wait()


class Meter:
    """Measures one square picture stream (frames of the same size, at `fps`)."""

    def __init__(self, size: int, fps: float):
        self.fps = fps
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
        c, self.half = (size - 1) / 2, size / 2
        self.r2 = (yy - c) ** 2 + (xx - c) ** 2
        self.disk = self.r2 <= (0.92 * self.half) ** 2
        r = (np.sqrt(self.r2) / (0.92 * self.half)).ravel()
        sector = (((np.arctan2(yy - c, xx - c) + np.pi) / (2 * np.pi) * N_DIR).astype(int) % N_DIR).ravel()
        order = np.argsort(r, kind="stable")
        self.dir_idx = [order[sector[order] == k] for k in range(N_DIR)]      # each direction, inner -> outer
        self.dir_r = [np.minimum(r[i], 1.0) for i in self.dir_idx]
        k = int(round(size / 32)) | 1
        self.k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        self.lag_m = max(1, int(round(0.5 * fps)))
        self.lag_e = max(1, int(round(5.0 * fps)))
        self.hist, self.coarse, self.steps = [], [], []
        self.rows = []

    def add(self, rgb_u8: np.ndarray) -> dict:
        """Measure one frame and append its qualities to self.rows.

        Static qualities come from this frame alone (luma, lit mask, gradients, blurred disk). Time
        qualities compare a half-size luma image with the one 0.5 s back (motion) and a blurred copy
        with the one 5 s back (evolution); they are nan until that much history exists. jerk here is
        the change of `step` (mean absolute change between consecutive frames) from one frame to the
        next; jerk_ratio turns it into the window measure.

        Args:
            rgb_u8: square RGB frame, uint8, of the Meter's size.

        Returns:
            The row: the nine qualities plus `step`.
        """
        rgb = rgb_u8.astype(np.float32) / 255.0
        luma = rgb @ W709
        lit = luma > LIT
        nlit = max(int(lit.sum()), 1)
        gy, gx = np.gradient(luma)
        grad = np.hypot(gx, gy)
        blur = cv2.GaussianBlur(luma, (0, 0), 3)
        inside = self.disk & (blur > 0.02)
        row = {"brightness": float(luma.mean()),
               "density": float((lit & self.disk).sum() / self.disk.sum()),
               "warmth": float((rgb[..., 0] - rgb[..., 2])[lit].sum() / nlit),
               "folds": float(grad[lit].sum() / nlit),
               "opening": self.opening(rgb),
               "depth": float(blur[inside].std() / (blur[inside].mean() + 1e-6)) if inside.any() else 0.0}
        small = cv2.resize(luma, (luma.shape[1] // 2, luma.shape[0] // 2), interpolation=cv2.INTER_AREA)
        coarse = cv2.GaussianBlur(small, (0, 0), 4)
        self.hist.append(small)
        self.coarse.append(coarse)
        step = float(np.abs(small - self.hist[-2]).mean()) if len(self.hist) > 1 else np.nan
        self.steps.append(step)
        row["motion"] = float(np.abs(small - self.hist[-1 - self.lag_m]).mean()) if len(self.hist) > self.lag_m else np.nan
        row["evolution"] = float(np.abs(coarse - self.coarse[-1 - self.lag_e]).mean()) if len(self.coarse) > self.lag_e else np.nan
        row["jerk"] = abs(step - self.steps[-2]) if len(self.steps) > 2 else np.nan
        row["step"] = step
        if len(self.hist) > self.lag_e:
            self.hist.pop(0)
            self.coarse.pop(0)
        self.rows.append(row)
        return row

    def opening(self, rgb: np.ndarray) -> float:
        """How far the white light reaches: 0 gathered at the centre, about 0.8 spread to the edge.

        The minimum over RGB ignores the coloured halo and a morphological opening removes thin lines;
        then for each of N_DIR directions the radius holding half of that light is found. The 25th
        percentile over directions keeps light that reaches the edge on one side only low.
        """
        white = cv2.morphologyEx(rgb.min(-1), cv2.MORPH_OPEN, self.k_open).ravel()
        reach = []
        for idx, rr in zip(self.dir_idx, self.dir_r):
            cs = np.cumsum(white[idx])
            reach.append(float(rr[np.searchsorted(cs, 0.5 * cs[-1])]) if cs[-1] > 0 else 0.0)
        return float(np.percentile(reach, 25))


def jerk_ratio(rows, a: int = 0, b: int | None = None) -> float:
    """Window value of jerk: mean |change of the step| / mean step."""
    st = np.array([r["step"] for r in rows[a:b]], float)
    jk = np.array([r["jerk"] for r in rows[a:b]], float)
    return float(np.nanmean(jk) / (np.nanmean(st) + 1e-9))
