"""Stage 2, "look and smell": rules of thumb on the signal measurements.

Deliberately conservative. It's confident only about sounds with an unmistakable
shape (kicks, hats). It can tell "something pitched" from "drums" but not a sax
from a voice, so those guesses stay weak and get settled by the AI stage or by you.
"""

from __future__ import annotations

from .features import Features
from .guess import Guess


def _g(label: str, conf: float, reason: str) -> Guess:
    return Guess(label, conf, "signal", reason)


def guess(f: Features) -> list[Guess]:
    b = f.bands
    pitched = f.harmonicity > 0.6 and f.f0 is not None
    noisy = f.flatness > 0.12
    out: list[Guess] = []

    if f.is_one_shot:
        if b["low"] > 0.55 and f.centroid < 400 and f.decay < 0.8:
            out.append(_g("Kick", 0.75, "short hit, energy mostly below 150 Hz, quick fade"))
        elif b["high"] > 0.6 and noisy:
            if f.decay < 0.5:
                out.append(_g("Hat", 0.75, "short noisy hit, energy mostly above 4 kHz"))
            else:
                out.append(_g("Cymbal", 0.7, "noisy hit above 4 kHz with a long ring"))
        elif noisy and b["mid"] + b["high"] > 0.5 and b["low"] < 0.3:
            out += [
                _g("Snare", 0.5, "noisy mid/high hit"),
                _g("Clap", 0.35, "noisy mid/high hit"),
                _g("Perc", 0.25, "noisy hit"),
            ]
        elif pitched and f.f0 < 250 and b["low"] + b["lowmid"] > 0.7:
            out += [
                _g("Tom", 0.4, f"low pitched hit (~{f.f0:.0f} Hz)"),
                _g("Bass", 0.35, f"low pitched note (~{f.f0:.0f} Hz)"),
                _g("Kick", 0.3, "low hit"),
            ]
        elif pitched:
            out += [
                _g("Keys", 0.35, f"single pitched note (~{f.f0:.0f} Hz)"),
                _g("Synth", 0.35, f"single pitched note (~{f.f0:.0f} Hz)"),
                _g("Perc", 0.2, "pitched hit"),
            ]
        else:
            out += [_g("Perc", 0.45, "short hit that isn't clearly a kick, snare or hat"),
                    _g("Other", 0.25, "short sound")]
        return out

    # Longer material: loops, phrases, chops from songs, textures.
    many_hits = f.onset_rate > 1.5
    # Hats and snares leave noisy energy up top; bass lines and most melodies don't.
    drummy = many_hits and f.hf_noise > 0.3 and b["mid"] + b["high"] > 0.08
    if drummy:
        out.append(_g("Drum Loop", 0.65 if f.harmonicity < 0.7 else 0.5,
                      f"{f.onsets} hits with noisy top end (hats/snares)"))
    if pitched and f.f0 < 180 and b["low"] + b["lowmid"] > 0.75 and not drummy:
        out.append(_g("Bass", 0.6, f"pitched line around {f.f0:.0f} Hz, energy low"))
    elif f.harmonicity > 0.5 and not drummy:
        # Clearly melodic, but which instrument is beyond simple rules.
        for label in ("Vocal", "Sax", "Guitar", "Keys", "Synth"):
            out.append(_g(label, 0.2, "melodic phrase; instrument unclear from signal alone"))
    spread = min(b.values())
    if many_hits and 0.25 <= f.harmonicity <= 0.6 and spread > 0.05:
        out.append(_g("Song Sample", 0.45, "full-range sound with both hits and pitch, like a mixed record"))
    if not many_hits and f.harmonicity < 0.3 and noisy:
        out.append(_g("Other", 0.5, "steady, unpitched sound with few hits"))
    if not out:
        out.append(_g("Other", 0.3, "doesn't match any rule"))
    return sorted(out, key=lambda g: -g.confidence)
