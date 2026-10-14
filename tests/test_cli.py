import csv

from hw2live.labeler.cli import main


def test_scan_learn_eval(tmp_path, write_wav, capsys):
    memory = str(tmp_path / "memory.jsonl")
    write_wav("kick", "BD_01.wav", folder="samples")
    write_wav("hat", "001_1.WAV", folder="samples")
    write_wav("melody", "002_1.WAV", folder="samples")
    out = tmp_path / "scan.csv"

    assert main(["--ai", "off", "--memory", memory, "scan", str(tmp_path / "samples"), "--csv", str(out)]) == 0
    rows = {r["path"].split("/")[-1].split("\\")[-1]: r for r in csv.DictReader(out.open())}
    assert rows["BD_01.wav"]["label"] == "Kick"
    assert rows["001_1.WAV"]["label"] == "Hat"
    assert rows["002_1.WAV"]["needs_review"] == "yes"

    # Correct the uncertain one in the CSV and teach it.
    lines = list(csv.DictReader(out.open()))
    for row in lines:
        if row["path"].endswith("002_1.WAV"):
            row["correct_label"] = "sax"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=lines[0].keys())
        w.writeheader()
        w.writerows(lines)
    assert main(["--ai", "off", "--memory", memory, "learn", str(out)]) == 0

    truth = tmp_path / "truth.csv"
    truth.write_text("file,label\nBD_01.wav,Kick\n001_1.WAV,Hat\n002_1.WAV,Sax\n")
    capsys.readouterr()
    main(["--ai", "off", "--memory", memory, "eval", str(tmp_path / "samples"), "--truth", str(truth), "--use-memory"])
    assert "Top pick correct:       3/3" in capsys.readouterr().out


def test_labels_command(capsys):
    assert main(["labels"]) == 0
    out = capsys.readouterr().out
    assert "Sax" in out and "Song Sample" in out
