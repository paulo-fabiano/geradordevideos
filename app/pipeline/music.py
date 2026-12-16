"""Trilha de fundo gerada por código: zero direitos autorais, sempre gratuita.

Uma batida leve estilo "lo-fi curioso": pad de acordes, arpejo, baixo, bumbo e chimbal.
"""
import random
from pathlib import Path

import numpy as np

from .tts import write_wav

SR = 44100
# graus da escala maior: (semitom da tônica, é menor?)
DEGREES = {"I": (0, False), "ii": (2, True), "iii": (4, True), "IV": (5, False), "V": (7, False), "vi": (9, True)}
PROGRESSIONS = [
    ["I", "V", "vi", "IV"],
    ["vi", "IV", "I", "V"],
    ["I", "vi", "IV", "V"],
    ["ii", "V", "I", "vi"],
    ["I", "IV", "vi", "V"],
]


def _hz(semitone_from_a4: float) -> float:
    return 440.0 * 2 ** (semitone_from_a4 / 12)


def _env(n, attack, release):
    e = np.ones(n)
    a, r = min(int(attack * SR), n), min(int(release * SR), n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def generate(out_path: Path, duration: float, seed: int = 0) -> Path:
    rnd = random.Random(seed)
    bpm = rnd.choice([88, 96, 104, 112])
    beat = 60.0 / bpm
    bar = beat * 4
    prog = rnd.choice(PROGRESSIONS)
    key = rnd.choice([-9, -7, -5, -4, -2])  # tônica relativa a A4 (C4=-9, D4=-7, ...)
    total = int((duration + 1) * SR)
    out = np.zeros(total)
    rng = np.random.default_rng(seed)

    n_bars = int(np.ceil(duration / bar)) + 1
    for b in range(n_bars):
        root, minor = DEGREES[prog[b % len(prog)]]
        tones = [root, root + (3 if minor else 4), root + 7]
        start = int(b * bar * SR)
        if start >= total:
            break
        # pad
        n = min(int(bar * SR), total - start)
        t = np.arange(n) / SR
        pad = np.zeros(n)
        for st in tones:
            f = _hz(key + st - 12)
            pad += np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t + 0.3)
        out[start:start + n] += 0.05 * pad * _env(n, 0.25, 0.35)
        # baixo (tempos 1 e 3)
        for beat_i in (0, 2):
            s = start + int(beat_i * beat * SR)
            m = min(int(beat * 1.8 * SR), total - s)
            if m <= 0:
                continue
            tt = np.arange(m) / SR
            out[s:s + m] += 0.16 * np.sin(2 * np.pi * _hz(key + root - 24) * tt) * np.exp(-tt * 2.5) * _env(m, 0.01, 0.05)
        # arpejo em colcheias
        pattern = rnd.choice([[0, 1, 2, 1], [0, 2, 1, 2], [2, 1, 0, 1]])
        for k in range(8):
            s = start + int(k * beat / 2 * SR)
            m = min(int(beat / 2 * SR), total - s)
            if m <= 0:
                continue
            tt = np.arange(m) / SR
            f = _hz(key + tones[pattern[k % 4]] + (12 if k >= 4 else 0))
            tone = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 3 * f * tt)
            out[s:s + m] += 0.045 * tone * np.exp(-tt * 9)
        # bateria
        if b == 0:
            continue  # primeiro compasso sem bateria (entrada suave)
        for k in range(4):
            s = start + int(k * beat * SR)
            m = min(int(0.25 * SR), total - s)
            if m <= 0:
                continue
            tt = np.arange(m) / SR
            if k in (0, 2):
                f = 50 + 70 * np.exp(-tt * 30)
                out[s:s + m] += 0.35 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 12)
            else:
                out[s:s + m] += 0.12 * rng.standard_normal(m) * np.exp(-tt * 18)  # caixa suave
            hs = s + int(beat / 2 * SR)
            hm = min(int(0.05 * SR), total - hs)
            if hm > 0:
                out[hs:hs + hm] += 0.04 * rng.standard_normal(hm) * np.exp(-np.arange(hm) / SR * 80)

    out = out[: int(duration * SR)]
    out *= _env(len(out), 1.0, 2.0)
    peak = np.max(np.abs(out)) or 1.0
    write_wav(out_path, out / peak * 0.7 * 32767, SR)
    return out_path
