import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elvox import dataset  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("index", type=Path)
    args = parser.parse_args()
    good = bad = 0
    with open(args.index, encoding="utf-8-sig", newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            try:
                dataset.add(args.index.parent / row["audio_path"],
                            row["speaker_id"], row["transcript"],
                            row["language"], row["recording_type"])
                good += 1
            except (ValueError, KeyError) as exc:
                bad += 1
                print(f"Line {line} skipped: {exc}")
    print(f"Imported {good}, skipped {bad}.")


if __name__ == "__main__":
    main()
