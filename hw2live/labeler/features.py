"""Signal measurements: the "look and smell" of a sample.

Plain numpy, no AI. These numbers feed the rule-based stage and also act as a
fingerprint for remembering your own corrections when the AI model isn't installed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .audio import Audio

N_FFT = 2048
HOP = 512
PITCH_FRAME = 4096
SILENCE_DB = -50.0  # relative to the loudest frame
EPS = 1e-12

# Coarse bands (Hz) for the rules: low thump, body, presence, air.
BANDS = {"low": (0, 150), "lowmid": (150, 800), "mid": (800, 4000), "high": (4000, None)}

# Fine log-spaced bands for the fingerprint.
SHAPE_BANDS = 32
SHAPE_FMIN, SHAPE_FMAX = 30.0, 16000.0


@dataclass
class Features:
    duration: float      # seconds of sound after trimming silence
    bands: dict          # fraction of energy per coarse band (sums to 1)
    centroid: float      # spectral centre of mass, Hz
    flatness: float      # 0 = pure tone .. 1 = white noise
    hf_noise: float      # flatness above 2 kHz only (hats, snares, cymbals)
    onsets: int          # number of distinct hits
    onset_rate: float    # hits per second
    attack: float        # seconds from start to loudest point
    decay: float         # seconds from loudest point to 20 dB quieter
    f0: float | None     # main pitch in Hz, if there is a stable one
    harmonicity: float   # 0..1, how periodic/pitched the sound is
    shape: np.ndarray    # normalised spectral shape, SHAPE_BANDS values in 0..1

    @property
    def is_one_shot(self) -> bool:
        return self.duration < 1.5 and self.onsets <= 2

    def vector(self) -> np.ndarray:
        """Fingerprint for nearest-neighbour matching against remembered samples."""
        extras = np.array([
            min(np.log1p(self.duration) / np.log1p(30.0), 1.0),
            min(self.onset_rate / 10.0, 1.0),
            self.flatness,
            self.hf_noise,
            self.harmonicity,
            min(np.log2(max(self.centroid, 20.0) / 20.0) / 10.0, 1.0),
            *self.bands.values(),
        ])
        return np.concatenate([self.shape, extras]).astype(np.float32)


def _frames(x: np.ndarray, size: int, hop: int) -> np.ndarray:
    if len(x) < size:
        x = np.pad(x, (0, size - len(x)))
    return np.lib.stride_tricks.sliding_window_view(x, size)[::hop]


def _trim(x: np.ndarray, sr: int) -> np.ndarray:
    hop = 256
    rms = np.sqrt(np.mean(_frames(x, hop, hop) ** 2, axis=1) + EPS)
    db = 20 * np.log10(rms / rms.max())
    loud = np.flatnonzero(db > SILENCE_DB)
    if len(loud) == 0:
        return x
    return x[loud[0] * hop:(loud[-1] + 1) * hop]


def _flatness(power: np.ndarray) -> float:
    """Noisiness (0..1), measured only where the sound actually has energy.

    Over the whole spectrum a hi-hat looks "tonal" because everything below 5 kHz is
    empty. Within 40 dB of each frame's peak, noise is flat (~0.5) and tones are spiky.
    """
    energy = power.sum(axis=1)
    keep = energy > energy.max() * 1e-3
    values, weights = [], []
    for frame, e in zip(power[keep], energy[keep]):
        band = frame[frame > frame.max() * 1e-4]
        if len(band) < 8:
            values.append(0.0)
        else:
            values.append(np.exp(np.mean(np.log(band))) / np.mean(band))
        weights.append(e)
    if not values:
        return 0.0
    return float(np.clip(np.average(values, weights=weights), 0, 1))


def _onsets(mag: np.ndarray, frame_energy: np.ndarray) -> int:
    """Count hits using spectral flux on a log-compressed spectrogram."""
    comp = np.log1p(100.0 * mag / (mag.max() + EPS))
    comp = np.vstack([np.zeros((1, comp.shape[1])), comp])  # sound starts from silence
    flux = np.maximum(np.diff(comp, axis=0), 0).mean(axis=1)
    if flux.max() <= 0:
        return 0
    # Adaptive threshold: well above the typical flux and a fraction of the biggest hit.
    med = np.median(flux)
    mad = np.median(np.abs(flux - med)) + EPS
    thr = max(med + 4 * mad, 0.2 * flux.max())
    gate = np.concatenate([[True], frame_energy > frame_energy.max() * 1e-3])
    min_gap = 5  # frames, ~60 ms
    count, last = 0, -min_gap
    for i in range(len(flux)):
        left = flux[i - 1] if i > 0 else 0.0
        right = flux[i + 1] if i + 1 < len(flux) else 0.0
        if flux[i] > thr and flux[i] > left and flux[i] >= right and gate[i] and i - last >= min_gap:
            count += 1
            last = i
    return count


def _pitch(x: np.ndarray, sr: int) -> tuple[float | None, float]:
    """Autocorrelation pitch tracker. Returns (f0, harmonicity)."""
    frames = _frames(x, PITCH_FRAME, PITCH_FRAME // 2)
    energy = (frames ** 2).sum(axis=1)
    if energy.max() <= 0:
        return None, 0.0
    order = np.argsort(energy)[::-1]
    order = [i for i in order[:40] if energy[i] > energy.max() * 1e-3]
    window = np.hanning(PITCH_FRAME)
    # Autocorrelation of the window itself, to undo its bias toward short lags.
    w_ac = np.fft.irfft(np.abs(np.fft.rfft(window, 2 * PITCH_FRAME)) ** 2)[:PITCH_FRAME]
    w_ac /= w_ac[0]
    lo, hi = int(sr / 1500), min(int(sr / 40), PITCH_FRAME - 1)
    valid = w_ac[lo:hi] > 0.25
    f0s, clarities = [], []
    for i in order:
        frame = frames[i] * window
        ac = np.fft.irfft(np.abs(np.fft.rfft(frame, 2 * PITCH_FRAME)) ** 2)[:PITCH_FRAME]
        if ac[0] <= 0:
            continue
        r = np.where(valid, ac[lo:hi] / ac[0] / w_ac[lo:hi], 0.0)
        # Smooth (low) sounds correlate with themselves at every short lag, so only
        # look at peaks after the autocorrelation first drops below zero.
        crossing = np.flatnonzero(ac[:hi] < 0)
        start = max(int(crossing[0]) - lo, 0) if len(crossing) else len(r)
        peaks = [i for i in range(max(start, 1), len(r) - 1) if r[i] >= r[i - 1] and r[i] > r[i + 1]]
        if not peaks:
            clarities.append(0.0)
            continue
        best = max(r[i] for i in peaks)
        if best <= 0:
            clarities.append(0.0)
            continue
        # Take the shortest-lag peak that is nearly as good, to avoid octave-down errors.
        lag = lo + next(i for i in peaks if r[i] >= 0.9 * best)
        clarities.append(float(np.clip(best, 0, 1)))
        f0s.append(sr / lag)
    if not clarities:
        return None, 0.0
    harmonicity = float(np.median(clarities))
    voiced = [f for f, c in zip(f0s, clarities) if c > 0.5]
    return (float(np.median(voiced)) if voiced else None), harmonicity


def extract(audio: Audio) -> Features:
    sr = audio.sr
    x = _trim(audio.samples.astype(np.float32), sr)
    duration = len(x) / sr
    padded = np.concatenate([x, np.zeros(N_FFT, dtype=np.float32)])

    window = np.hanning(N_FFT).astype(np.float32)
    spec = np.fft.rfft(_frames(padded, N_FFT, HOP) * window, axis=1)
    mag = np.abs(spec)
    power = mag ** 2
    freqs = np.fft.rfftfreq(N_FFT, 1 / sr)

    frame_energy = power.sum(axis=1)
    weights = frame_energy / (frame_energy.sum() + EPS)
    centroid = float(weights @ ((power @ freqs) / (frame_energy + EPS)))
    flatness = _flatness(power)
    # Noisiness of the top end alone: hats and snares make it high, a bass line has none.
    top = power[:, freqs >= 2000]
    hf_noise = _flatness(top) if top.sum() > 0.01 * power.sum() else 0.0

    total = power.sum(axis=0)
    band_energy = {}
    for name, (f_lo, f_hi) in BANDS.items():
        sel = (freqs >= f_lo) & ((freqs < f_hi) if f_hi else True)
        band_energy[name] = float(total[sel].sum())
    band_sum = sum(band_energy.values()) + EPS
    bands = {k: v / band_sum for k, v in band_energy.items()}

    edges = np.geomspace(SHAPE_FMIN, min(SHAPE_FMAX, sr / 2), SHAPE_BANDS + 1)
    shape = np.array([total[(freqs >= a) & (freqs < b)].sum() for a, b in zip(edges[:-1], edges[1:])])
    shape = np.log10(shape + EPS)
    shape = np.clip(shape - shape.max(), -8, 0) / 8 + 1

    onsets = _onsets(mag, frame_energy)

    env_db = 10 * np.log10(frame_energy + EPS)
    peak = int(np.argmax(env_db))
    below = np.flatnonzero(env_db[peak:] < env_db[peak] - 20)
    decay = (below[0] if len(below) else len(env_db) - peak) * HOP / sr
    attack = peak * HOP / sr

    f0, harmonicity = _pitch(x, sr)

    return Features(
        duration=duration,
        bands=bands,
        centroid=centroid,
        flatness=flatness,
        hf_noise=hf_noise,
        onsets=onsets,
        onset_rate=onsets / max(duration, 0.25),
        attack=attack,
        decay=decay,
        f0=f0,
        harmonicity=harmonicity,
        shape=shape,
    )
