"""Synthetic test sounds. Crude, but each has the shape its real counterpart has."""

from __future__ import annotations

import numpy as np

SR = 44100
_rng = np.random.default_rng(7)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def _norm(x: np.ndarray) -> np.ndarray:
    return (0.8 * x / (np.abs(x).max() + 1e-12)).astype(np.float32)


def _highpass(x: np.ndarray, hz: float) -> np.ndarray:
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / SR) < hz] = 0
    return np.fft.irfft(spec, len(x))


def _bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(spec, len(x))


def kick(length: float = 0.5) -> np.ndarray:
    t = _t(length)
    freq = 45 + 105 * np.exp(-t / 0.03)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return _norm(np.sin(phase) * np.exp(-t / 0.12))


def hat(length: float = 0.15) -> np.ndarray:
    t = _t(length)
    return _norm(_highpass(_rng.standard_normal(len(t)), 7000) * np.exp(-t / 0.03))


def cymbal(length: float = 1.2) -> np.ndarray:
    t = _t(length)
    return _norm(_highpass(_rng.standard_normal(len(t)), 5000) * np.exp(-t / 0.5))


def snare(length: float = 0.3) -> np.ndarray:
    t = _t(length)
    noise = _bandpass(_rng.standard_normal(len(t)), 1000, 9000) * np.exp(-t / 0.07)
    body = 0.4 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.04)
    return _norm(noise + body)


def _tone(f0: float, length: float, harmonics: int = 8, decay: float = 0.4) -> np.ndarray:
    t = _t(length)
    x = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, harmonics + 1))
    return x * np.exp(-t / decay) * np.minimum(1, t / 0.005)


def bass_loop(bpm: float = 120, bars: int = 2) -> np.ndarray:
    beat = 60 / bpm
    notes = [55.0, 55.0, 73.4, 65.4] * (bars * 4 // 4)
    return _norm(np.concatenate([_tone(f, beat, harmonics=5, decay=0.3) for f in notes][: bars * 4]))


def melody(bpm: float = 100, bars: int = 2) -> np.ndarray:
    beat = 60 / bpm
    notes = [440.0, 494.0, 523.3, 587.3, 523.3, 494.0, 440.0, 392.0]
    return _norm(np.concatenate([_tone(f, beat, harmonics=6, decay=0.8) for f in notes][: bars * 4]))


def drum_loop(bpm: float = 120, bars: int = 2) -> np.ndarray:
    step = 60 / bpm / 2  # eighth notes
    out = np.zeros(int(bars * 8 * step * SR) + SR)
    k, s, h = kick(), snare(), hat()
    for i in range(bars * 8):
        pos = int(i * step * SR)
        out[pos:pos + len(h)] += 0.5 * h
        if i % 4 == 0:
            out[pos:pos + len(k)] += k
        if i % 4 == 2:
            out[pos:pos + len(s)] += 0.8 * s
    return _norm(out[: int(bars * 8 * step * SR)])


def texture(length: float = 5.0) -> np.ndarray:
    t = _t(length)
    noise = np.cumsum(_rng.standard_normal(len(t)))  # brown-ish noise
    noise -= np.convolve(noise, np.ones(2000) / 2000, mode="same")
    return _norm(noise * (0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * t)))


SOUNDS = {
    "kick": kick,
    "hat": hat,
    "cymbal": cymbal,
    "snare": snare,
    "bass_loop": bass_loop,
    "melody": melody,
    "drum_loop": drum_loop,
    "texture": texture,
}
