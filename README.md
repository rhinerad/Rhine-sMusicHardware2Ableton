# Hardware2Ableton

Pull named projects off a **Digitakt II**, **RC-505** and **RC-600**, label every sample
(Kick, Vocal, Sax...), and build an Ableton Live Set with tracks named after the device
the sample came from and what it is, e.g. `RC-505 · T3 · Sax`.

Status:

| Part | State |
|---|---|
| Hardware recon (what's actually on the devices) | Prompt ready: [`docs/agent-prompts/01-hardware-recon.md`](docs/agent-prompts/01-hardware-recon.md) |
| **Sample labeler** | **Working**: `hw2live-label` |
| Boss RC-505 / RC-600 extractor | Waiting on recon |
| Digitakt II extractor | Waiting on recon |
| Ableton `.als` writer | Waiting on recon (needs the template probe) |

## Install

Requires Python 3.10+.

```bash
pip install -e .          # labeler without the AI stage
pip install -e ".[ai]"    # + AI listening stage (PyTorch; the model downloads ~700 MB on first run)
```

## Sample labeler

It works like a funnel. Cheap, certain checks go first, and anything still uncertain is put to you:

```
 exact file you labeled before ─► done
 file / track / memory name     ─► done if clear          "BD_808.wav" → Kick
 sounds like one you labeled    ─► done if very close     learns YOUR sax, YOUR voice
 AI model (if installed)        ─► done if confident      "sounds 82% like a saxophone"
 signal rules                   ─► done if confident      short + low thump → Kick
 otherwise                      ─► combined best guess, flagged "?" for review
```

Labels: **Drums** (Kick, Snare, Clap, Hat, Cymbal, Tom, Perc, Drum Loop) · **Keys** (Keys, Synth) ·
**Vocal** · **Bass** · **Guitar** · **Sax** · **Song Sample** (chops from records) · **Other**.
Edit [`hw2live/labeler/labels.py`](hw2live/labeler/labels.py) to change them.

```bash
hw2live-label scan path/to/samples --review        # label, then ask about the uncertain ones
hw2live-label scan path/to/samples --csv out.csv   # or: write a CSV, fix the correct_label column...
hw2live-label learn out.csv                        # ...and teach it from your fixes
hw2live-label eval path/to/test_set --truth truth.csv   # measure accuracy (truth.csv: file,label)
hw2live-label labels                               # show the vocabulary
```

During review: press Enter to accept the top guess, type a number or a label name, or press `p` to hear the sample.
Your answers are saved in `~/.hw2live/label_memory.jsonl`, so the same file, or one that sounds
very close, gets labeled automatically next time.

Options: `--ai on|off|auto` (default `auto`: use the AI stage if it's installed) and `--memory PATH`.

### Accuracy

The name and memory stages are reliable. The signal rules only commit to sounds with an unmistakable
shape (kicks, hats, cymbals, clear drum loops and bass lines). They can tell that something is melodic,
but not whether it's a sax or a voice, so those go to the AI stage or to you. The AI stage hasn't yet
been measured on real samples. Run `eval` on a set of samples you've labeled yourself to see how it does on your material.

## Tests

```bash
pip install -e ".[dev]" && pytest
```

The tests use synthetic sounds. If PyTorch is installed, the AI-stage tests run on a tiny
random model, which checks the plumbing only, not accuracy.

## License

MIT. See [LICENSE](LICENSE).
