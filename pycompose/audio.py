"""Lightweight procedural WAV sound-effect generators (gunshot, hit, jump, reload)."""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


def _write_wav(path: Path, samples: list[float], sample_rate: int = 22050) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            v = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(v * 32767)))
        wf.writeframes(bytes(frames))
    return str(path)


def make_gunshot_wav(path: str | Path) -> str:
    """Generate a short gunshot WAV sound effect at path and return its string path."""
    sr = 22050
    n = int(sr * 0.14)
    rng = random.Random(1)
    samples = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 30.0)
        punch = math.sin(math.tau * (180.0 - t * 650.0) * t) * math.exp(-t * 40.0)
        noise = (rng.random() * 2.0 - 1.0) * env
        samples.append(0.65 * noise + 0.55 * punch)
    return _write_wav(Path(path), samples, sr)


def make_hit_wav(path: str | Path) -> str:
    """Generate a short hit-marker WAV sound effect at path and return its string path."""
    sr = 22050
    n = int(sr * 0.09)
    samples = [
        math.sin(math.tau * (520.0 + i * 0.02) * (i / sr)) * math.exp(-(i / sr) * 35.0) * 0.7
        for i in range(n)
    ]
    return _write_wav(Path(path), samples, sr)


def make_jump_wav(path: str | Path) -> str:
    """Generate a short jump WAV sound effect at path and return its string path."""
    sr = 22050
    n = int(sr * 0.12)
    samples = []
    for i in range(n):
        t = i / sr
        freq = 160.0 + t * 900.0
        env = math.sin(math.pi * (i / n))
        samples.append(math.sin(math.tau * freq * t) * env * 0.45)
    return _write_wav(Path(path), samples, sr)


def make_reload_wav(path: str | Path) -> str:
    """Generate a short reload click WAV sound effect at path and return its string path."""
    sr = 22050
    n = int(sr * 0.16)
    samples = []
    for i in range(n):
        t = i / sr
        click1 = math.exp(-((t - 0.02) * 140.0) ** 2)
        click2 = math.exp(-((t - 0.11) * 140.0) ** 2)
        samples.append((click1 + click2) * 0.55 * math.sin(math.tau * 780.0 * t))
    return _write_wav(Path(path), samples, sr)
