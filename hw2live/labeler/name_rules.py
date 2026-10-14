"""Stage 1, "read the label": guess from file names and other text.

Digitakt samples are usually named ("BD_808_03", "OpenHat"), so this is free and
nearly always right. Boss loops are just numbered ("001_1.WAV") and fall through.
"""

from __future__ import annotations

import re

from .guess import Guess

# Whole words (and common joined forms) → label.
WORDS = {
    "Kick": {"kick", "kik", "kck", "bassdrum", "kickdrum"},
    "Snare": {"snare", "snr", "rimshot", "sidestick"},
    "Clap": {"clap", "claps", "clp", "handclap"},
    "Hat": {"hat", "hats", "hihat", "hihats", "hh", "openhat", "closedhat", "ohh", "chh"},
    "Cymbal": {"cymbal", "cym", "crash", "ride", "china", "splash"},
    "Tom": {"tom", "toms", "floortom"},
    "Perc": {"perc", "percussion", "shaker", "shk", "conga", "bongo", "cowbell", "tamb",
             "tambourine", "clave", "claves", "rim", "block", "triangle", "cabasa", "guiro"},
    "Drum Loop": {"drumloop", "drumloops", "break", "breaks", "breakbeat", "beat", "groove", "drums"},
    "Keys": {"keys", "key", "piano", "pno", "rhodes", "wurli", "wurlitzer", "organ", "epiano",
             "clav", "keyboard", "keyboards"},
    "Synth": {"synth", "syn", "pad", "pads", "lead", "arp", "stab", "chord", "chords", "pluck"},
    "Vocal": {"vocal", "vocals", "vox", "voc", "voice", "acapella", "acappella", "sing",
              "singing", "choir", "chant", "adlib", "adlibs", "harmony", "harmonies"},
    "Bass": {"bass", "bassline", "sub", "subbass", "basses"},
    "Guitar": {"guitar", "gtr", "guit", "gtrs", "guitars", "riff", "strum"},
    "Sax": {"sax", "saxophone", "saxaphone", "alto", "tenor", "bari", "baritone", "soprano"},
    "Song Sample": {"song", "record", "vinyl", "chop", "flip", "sampled", "fullmix", "mix"},
    "Other": {"fx", "sfx", "noise", "texture", "foley", "riser", "impact", "sweep", "whoosh",
              "ambience", "ambient", "atmos", "field", "glitch"},
}

# Short drum-machine abbreviations: strong when they stand alone ("BD_01"), but
# they collide with ordinary words, so they score a bit lower.
ABBREVIATIONS = {
    "Kick": {"bd"},
    "Snare": {"sd", "sn"},
    "Clap": {"cp"},
    "Hat": {"oh", "ch"},
    "Cymbal": {"cy", "rd"},
    "Tom": {"lt", "mt"},
    "Perc": {"cb", "rs"},
    "Keys": {"ep"},
}

# Generic words that hint at an instrument but are often used for others
# ("sax riff", "vocal lead"). They only count when nothing more specific is named.
WEAK = {"riff", "strum", "lead", "arp", "stab", "chord", "chords", "pluck", "beat", "groove",
        "drums", "mix", "chop", "flip", "song", "record", "harmony", "harmonies", "key"}

LOOP_WORDS = {"loop", "loops", "lp", "groove", "beat", "pattern"}
DRUM_HITS = {"Kick", "Snare", "Clap", "Hat", "Cymbal", "Tom", "Perc"}

_LOOKUP: dict[str, tuple[str, float]] = {}
for _label, _words in WORDS.items():
    for _w in _words:
        _LOOKUP[_w] = (_label, 0.7 if _w in WEAK else 0.95)
for _label, _words in ABBREVIATIONS.items():
    for _w in _words:
        _LOOKUP.setdefault(_w, (_label, 0.85))


def tokens(text: str) -> list[str]:
    """'OpenHat_808-03' → ['open', 'hat', '808', '03', 'openhat']."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)          # camelCase
    text = re.sub(r"([A-Za-z])(\d)|(\d)([A-Za-z])", r"\1\3 \2\4", text)  # letter/digit
    words = [w for w in re.split(r"[^A-Za-z0-9]+", text.lower()) if w]
    # Also try neighbouring words joined, so "bass drum" → "bassdrum", "hi hat" → "hihat".
    joined = [a + b for a, b in zip(words, words[1:])]
    return words + joined


def guess(*texts: str, confidence_scale: float = 1.0) -> list[Guess]:
    """Guesses from any number of text snippets (file name, track name, memory name)."""
    found: dict[str, float] = {}
    hit_words: dict[str, str] = {}
    toks: list[str] = []
    for text in texts:
        toks += tokens(text)
    for tok in toks:
        if tok in _LOOKUP:
            label, conf = _LOOKUP[tok]
            if conf > found.get(label, 0):
                found[label] = conf
                hit_words[label] = tok
    # "bass drum" is a Kick, not Bass.
    if "Kick" in found and hit_words["Kick"] == "bassdrum":
        found.pop("Bass", None)

    if not found:
        return []
    if max(found.values()) >= 0.85:
        found = {k: v for k, v in found.items() if v >= 0.85}

    # Drum words + loop words → a drum loop rather than a single hit.
    is_loop = any(t in LOOP_WORDS for t in toks)
    if is_loop and (found.keys() & DRUM_HITS):
        found = {k: v for k, v in found.items() if k not in DRUM_HITS}
        found["Drum Loop"] = 0.9
        hit_words["Drum Loop"] = "drum words + loop"

    # Several different instruments named → less sure of any one.
    penalty = 1.0 if len(found) == 1 else 0.65
    return sorted(
        (Guess(label, conf * penalty * confidence_scale, "name", f"name contains '{hit_words[label]}'")
         for label, conf in found.items()),
        key=lambda g: -g.confidence,
    )
