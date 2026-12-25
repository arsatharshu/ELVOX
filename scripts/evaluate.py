import argparse
import csv
import statistics
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import jiwer
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from elvox import asr, audio  # noqa: E402


def clean(text):
    """Lower-case and drop punctuation, keeping Indic vowel signs."""
    return " ".join("".join(
        c for c in unicodedata.normalize("NFC", text.casefold())
        if unicodedata.category(c)[0] in "LMN" or c.isspace()).split())


def add_noise(clip, snr):
    noise = np.random.default_rng(0).standard_normal(clip.size)
    scale = np.sqrt(np.mean(clip ** 2) / 10 ** (snr / 10))
    return (clip + noise * scale).astype(np.float32)


def scores(items):
    refs = [i["reference"] for i in items]
    hyps = [i["hypothesis"] for i in items]
    return jiwer.wer(refs, hyps), jiwer.cer(refs, hyps)


def mos(path):
    groups = defaultdict(list)
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["naturalness"] and row["intelligibility"]:
                groups[row["voice"]].append((float(row["naturalness"]),
                                             float(row["intelligibility"])))
    for voice, values in groups.items():
        n, i = (statistics.mean(x) for x in zip(*values))
        print(f"{voice}: naturalness {n:.2f}, intelligibility {i:.2f} "
              f"({len(values)} ratings)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", nargs="?", type=Path)
    parser.add_argument("--root", type=Path, default=config.DATASET)
    parser.add_argument("--noise-reduction", action="store_true")
    parser.add_argument("--snr", type=float)
    parser.add_argument("--out", type=Path, default=Path("docs/results"))
    parser.add_argument("--mos", type=Path)
    args = parser.parse_args()
    if args.mos:
        return mos(args.mos)
    if not args.csv:
        parser.error("Give a metadata CSV.")
    with open(args.csv, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit("The CSV is empty.")
    asr.get_engine()  # load before timing
    items = []
    for row in rows:
        clip = audio.load_audio(args.root / row["audio_path"])
        if args.snr is not None:
            clip = add_noise(clip, args.snr)
        start = time.perf_counter()
        prepared = audio.preprocess(clip, args.noise_reduction)
        out = asr.transcribe(prepared, row["language"])
        took = time.perf_counter() - start
        items.append({"file": row["audio_path"], "speaker": row["speaker_id"],
                      "language": row["language"], "type": row["recording_type"],
                      "reference": clean(row["transcript"]),
                      "hypothesis": clean(out["text"]), "seconds": took,
                      "rtf": took / (clip.size / config.SAMPLE_RATE)})
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "predictions.csv", "w", encoding="utf-8",
              newline="") as f:
        writer = csv.DictWriter(f, fieldnames=items[0])
        writer.writeheader()
        writer.writerows(items)
    lines = ["# Measured results", "",
             f"Model: {config.ASR_ENGINE} {config.ASR_MODEL}. Noise reduction: "
             f"{args.noise_reduction}. Added noise SNR: {args.snr}. "
             f"Clips: {len(items)}.", "",
             "| Group | Clips | WER | CER |", "|---|---|---|---|"]
    for label, key in (("All", lambda i: ""), ("Speaker", lambda i: i["speaker"]),
                       ("Language", lambda i: i["language"]),
                       ("Type", lambda i: i["type"])):
        groups = defaultdict(list)
        for item in items:
            groups[key(item)].append(item)
        for name, group in sorted(groups.items()):
            wer, cer = scores(group)
            lines.append(f"| {label} {name} | {len(group)} | {wer:.1%} | {cer:.1%} |")
    lines += ["", "Median processing time: "
              f"{statistics.median(i['seconds'] for i in items):.2f} s. "
              "Median real-time factor: "
              f"{statistics.median(i['rtf'] for i in items):.2f}."]
    if any(i["type"] == "synthetic" for i in items):
        lines += ["", "**Contains synthetic audio. These numbers say nothing "
                      "about real electrolarynx users.**"]
    report = "\n".join(lines) + "\n"
    (args.out / "report.md").write_text(report, "utf-8")
    print(report)


if __name__ == "__main__":
    main()
