
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from elvox import audio, dataset  # noqa: E402

SPLITS = ("train", "validation", "test")


def assign(rows, key, seed):
    groups = sorted({key(r) for r in rows})
    if len(groups) < 3:
        sys.exit(f"Need at least 3 distinct groups, found {len(groups)}. "
                 "For a single speaker use --personal.")
    random.Random(seed).shuffle(groups)
    n_val = max(1, round(len(groups) * 0.1))
    n_test = max(1, round(len(groups) * 0.1))
    where = {g: "test" for g in groups[:n_test]}
    where.update({g: "validation" for g in groups[n_test:n_test + n_val]})
    return {s: [r for r in rows if where.get(key(r), "train") == s]
            for s in SPLITS}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--personal", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    ready = []
    for row in dataset.rows():
        source = config.DATASET / row["audio_path"]
        try:
            clip = audio.preprocess(audio.load_audio(source))
        except ValueError as exc:
            print(f"Skipped {source.name}: {exc}")
            continue
        if not 0.3 <= clip.size / config.SAMPLE_RATE <= 30:
            print(f"Skipped {source.name}: must be 0.3 to 30 seconds")
            continue
        relative = f"processed_audio/{row['speaker_id']}/{source.name}"
        target = config.DATASET / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(audio.wav_bytes(clip))
        ready.append({**row, "audio_path": relative})
    if args.personal:
        print("WARNING: personal split. Results apply to this speaker only.")
        key = lambda r: r["transcript"].casefold()
    else:
        key = lambda r: r["speaker_id"]
    for name, items in assign(ready, key, args.seed).items():
        dataset.write(items, config.DATASET / "splits" / name / "metadata.csv")
        print(f"{name}: {len(items)} clips, "
              f"{len({r['speaker_id'] for r in items})} speakers")


if __name__ == "__main__":
    main()
