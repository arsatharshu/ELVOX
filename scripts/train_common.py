import csv
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from elvox.audio import load_audio  # noqa: E402


class Split(torch.utils.data.Dataset):
    def __init__(self, name, language=None):
        path = config.DATASET / "splits" / name / "metadata.csv"
        if not path.exists():
            sys.exit("Run scripts/prepare_dataset.py first.")
        with open(path, encoding="utf-8-sig") as f:
            self.rows = [r for r in csv.DictReader(f)
                         if not language or r["language"] == language]
        if not self.rows:
            sys.exit(f"The {name} split has no clips for this selection.")

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        row = self.rows[i]
        return load_audio(config.DATASET / row["audio_path"]), row
