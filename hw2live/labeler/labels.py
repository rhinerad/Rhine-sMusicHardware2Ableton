"""The label vocabulary: what a sample can be called in Ableton.

Each label belongs to a family (used for grouping/colouring later) and carries
a few plain-English descriptions that the AI stage compares the audio against.
Edit this file to change the vocabulary.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Label:
    name: str
    family: str
    prompts: tuple[str, ...]


LABELS: tuple[Label, ...] = (
    # Drums
    Label("Kick", "Drums", ("a kick drum hit", "a bass drum one-shot", "an 808 kick")),
    Label("Snare", "Drums", ("a snare drum hit", "a snare one-shot", "a rimshot")),
    Label("Clap", "Drums", ("a hand clap sample", "an 808 clap")),
    Label("Hat", "Drums", ("a hi-hat hit", "a closed hi-hat", "an open hi-hat")),
    Label("Cymbal", "Drums", ("a crash cymbal", "a ride cymbal", "a splash cymbal")),
    Label("Tom", "Drums", ("a tom drum hit", "a floor tom")),
    Label("Perc", "Drums", ("a percussion hit", "a shaker", "a conga or bongo hit", "a cowbell")),
    Label("Drum Loop", "Drums", ("a drum loop", "a drum beat", "a breakbeat")),
    # Keys
    Label("Keys", "Keys", ("a piano", "an electric piano", "an organ", "a rhodes keyboard")),
    Label("Synth", "Keys", ("a synthesizer", "a synth lead", "a synth pad", "a synth chord stab")),
    # Voice
    Label("Vocal", "Vocals", ("a person singing", "a vocal recording", "a vocal chop", "a choir")),
    # Played instruments
    Label("Bass", "Bass", ("a bass guitar", "an electric bass line", "a synth bass line")),
    Label("Guitar", "Guitar", ("an electric guitar", "an acoustic guitar", "a guitar riff")),
    Label("Sax", "Sax", ("a saxophone", "a tenor saxophone solo", "an alto saxophone")),
    # Everything else
    Label("Song Sample", "Song Sample", (
        "a sample from a song with a full band",
        "a music recording with drums, bass and many instruments",
        "a sample from a vinyl record",
    )),
    Label("Other", "Other", ("random noise", "sound effects", "an ambient field recording", "people talking")),
)

_BY_NAME = {label.name.lower(): label for label in LABELS}

LABEL_NAMES: tuple[str, ...] = tuple(label.name for label in LABELS)


def get(name: str) -> Label:
    """Look up a label by name, case-insensitively. Raises KeyError if unknown."""
    try:
        return _BY_NAME[name.strip().lower()]
    except KeyError:
        raise KeyError(f"unknown label {name!r}; known: {', '.join(LABEL_NAMES)}") from None


def family_of(name: str) -> str:
    return get(name).family
