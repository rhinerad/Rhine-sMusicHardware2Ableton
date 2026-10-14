"""Command line for the labeler.

    hw2live-label scan  <files or folders> [--csv out.csv] [--review]
    hw2live-label learn <scan.csv>          # teach it from the 'correct_label' column
    hw2live-label eval  <folder> --truth truth.csv
    hw2live-label labels
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from .labels import LABEL_NAMES, LABELS, get
from .memory import DEFAULT_PATH, LabelMemory
from .pipeline import Labeler, LabelResult

AUDIO_EXTENSIONS = {".wav", ".aif", ".aiff", ".flac"}
CSV_FIELDS = ["path", "label", "family", "confidence", "decided_by", "needs_review",
              "alternatives", "reason", "correct_label"]


def find_audio(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            found += sorted(f for f in p.rglob("*") if f.suffix.lower() in AUDIO_EXTENSIONS)
        elif p.suffix.lower() in AUDIO_EXTENSIONS:
            found.append(p)
        else:
            print(f"skipping {p}: not an audio file or folder", file=sys.stderr)
    return found


def _ai_flag(args) -> bool | None:
    return {"auto": None, "on": True, "off": False}[args.ai]


def _alternatives(r: LabelResult) -> str:
    return ", ".join(f"{g.label} {g.confidence:.0%}" for g in r.alternatives[:3])


def _print_result(r: LabelResult, root: Path | None = None) -> None:
    flag = "  REVIEW" if r.needs_review else ""
    shown = os.path.relpath(r.path, root) if root else r.path
    print(f"{r.track_label:<12} {r.confidence:>4.0%}  {r.stage:<8} {shown}{flag}")
    if r.error:
        print(f"{'':<12}       error: {r.error}")


def _play(path: Path) -> None:
    try:
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
            return
        for player in (["afplay"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
            if shutil.which(player[0]):
                subprocess.Popen(player + [str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
        print("   (no audio player found)")
    except Exception as e:
        print(f"   (couldn't play: {e})")


def review(labeler: Labeler, results: list[LabelResult], root: Path | None = None) -> None:
    pending = [r for r in results if r.needs_review]
    if not pending:
        print("\nNothing needs review.")
        return
    print(f"\n{len(pending)} sample(s) need a decision. Your answers are remembered.\n")
    for n, r in enumerate(pending, 1):
        print(f"[{n}/{len(pending)}] {os.path.relpath(r.path, root) if root else r.path}")
        for i, g in enumerate(r.alternatives[:3], 1):
            print(f"   {i}) {g.label:<12} {g.confidence:>4.0%}   {g.reason[:90]}")
        while True:
            answer = input("   Enter = 1, a number, a label name, p = play, s = skip, q = quit: ").strip()
            if answer.lower() == "p":
                _play(r.path)
                continue
            if answer.lower() == "q":
                return
            if answer.lower() == "s":
                break
            if answer == "" or answer.isdigit():
                i = int(answer or 1) - 1
                if not 0 <= i < len(r.alternatives):
                    print("   no such option")
                    continue
                label = r.alternatives[i].label
            else:
                try:
                    label = get(answer).name
                except KeyError:
                    print(f"   unknown label; choose from: {', '.join(LABEL_NAMES)}")
                    continue
            labeler.remember(r.path, label, r)
            r.label, r.needs_review, r.stage, r.confidence = label, False, "you", 1.0
            r.reason = "confirmed in review"
            print(f"   → {label}\n")
            break


def write_csv(results: list[LabelResult], out: Path) -> None:
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in results:
            w.writerow({
                "path": str(r.path), "label": r.label, "family": r.family,
                "confidence": f"{r.confidence:.2f}", "decided_by": r.stage,
                "needs_review": "yes" if r.needs_review else "", "alternatives": _alternatives(r),
                "reason": r.reason if not r.error else f"error: {r.error}", "correct_label": "",
            })


def cmd_scan(args) -> int:
    files = find_audio(args.paths)
    if not files:
        print("No audio files found.", file=sys.stderr)
        return 1
    labeler = Labeler.create(_ai_flag(args), args.memory)
    root = Path(os.path.commonpath([str(f.parent) for f in files]))
    results = []
    for path in files:
        r = labeler.label(path)
        _print_result(r, root)
        results.append(r)
    if args.review:
        review(labeler, results, root)
    if args.csv:
        write_csv(results, Path(args.csv))
        print(f"\nWrote {args.csv}. Fill in 'correct_label' where it's wrong, then run: hw2live-label learn {args.csv}")
    summary = Counter("review" if r.needs_review else "you" if r.stage == "you" else "auto" for r in results)
    print(f"\n{len(results)} samples: {summary['auto']} labeled automatically, "
          f"{summary['you']} confirmed by you, {summary['review']} still need review.")
    return 0


def cmd_learn(args) -> int:
    labeler = Labeler.create(_ai_flag(args), args.memory)
    taught = 0
    with open(args.csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            correct = (row.get("correct_label") or "").strip()
            if not correct and args.confirm_all:
                correct = row["label"]
            if not correct:
                continue
            label = get(correct).name
            labeler.remember(row["path"], label)
            taught += 1
            print(f"{label:<12} ← {row['path']}")
    print(f"\nRemembered {taught} sample(s) in {labeler.memory.path}")
    return 0


def cmd_eval(args) -> int:
    """Measure accuracy against your own labels: truth CSV with columns file,label."""
    folder = Path(args.folder)
    truth: dict[Path, str] = {}
    with open(args.truth, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            truth[folder / row["file"]] = get(row["label"]).name
    memory_path = args.memory if args.use_memory else Path(tempfile.mkdtemp()) / "eval_memory.jsonl"
    labeler = Labeler.create(_ai_flag(args), memory_path)

    right = auto = auto_right = 0
    confusions: Counter = Counter()
    for path, expected in truth.items():
        r = labeler.label(path)
        ok = r.label == expected
        right += ok
        if not r.needs_review:
            auto += 1
            auto_right += ok
        if not ok:
            confusions[(expected, r.label)] += 1
        mark = "ok " if ok else "BAD"
        print(f"{mark} want {expected:<12} got {r.track_label:<12} {r.confidence:>4.0%} {r.stage:<8} {path.name}")
    n = len(truth)
    print(f"\nTop pick correct:       {right}/{n} ({right / n:.0%})")
    print(f"Labeled without asking: {auto}/{n} ({auto / n:.0%}), of which correct: "
          f"{auto_right}/{auto} ({auto_right / max(auto, 1):.0%})")
    if confusions:
        print("Most common mix-ups (wanted → got):")
        for (want, got), c in confusions.most_common(8):
            print(f"   {want} → {got}: {c}")
    return 0


def cmd_labels(_args) -> int:
    family = None
    for label in LABELS:
        if label.family != family:
            family = label.family
            print(f"\n{family}")
        print(f"   {label.name:<12} {'; '.join(label.prompts)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="hw2live-label", description="Label audio samples for Ableton track names.")
    p.add_argument("--ai", choices=["auto", "on", "off"], default="auto",
                   help="AI listening stage: auto = use it if installed (default)")
    p.add_argument("--memory", default=str(DEFAULT_PATH), help="where your corrections are remembered")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="label files or folders")
    s.add_argument("paths", nargs="+")
    s.add_argument("--csv", help="write results to a CSV")
    s.add_argument("--review", action="store_true", help="ask about uncertain samples")
    s.set_defaults(func=cmd_scan)

    l = sub.add_parser("learn", help="teach it from a scan CSV's 'correct_label' column")
    l.add_argument("csv")
    l.add_argument("--confirm-all", action="store_true", help="also remember rows left blank, as labeled")
    l.set_defaults(func=cmd_learn)

    e = sub.add_parser("eval", help="measure accuracy against labels you know are right")
    e.add_argument("folder")
    e.add_argument("--truth", required=True, help="CSV with columns file,label (file relative to folder)")
    e.add_argument("--use-memory", action="store_true", help="include your saved corrections (default: fresh)")
    e.set_defaults(func=cmd_eval)

    sub.add_parser("labels", help="list the label vocabulary").set_defaults(func=cmd_labels)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
