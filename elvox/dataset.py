import csv
import re
import threading
import uuid

import config
from elvox.audio import load_audio, normalize, wav_bytes
from elvox.languages import LANGUAGES

FIELDS = ["audio_path", "speaker_id", "transcript", "language",
          "sample_rate", "recording_type"]
_lock = threading.Lock()


def csv_path():
    return config.DATASET / "metadata" / "metadata.csv"


def rows():
    if not csv_path().exists():
        return []
    with open(csv_path(), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(items, path=None):
    path = path or csv_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(items)


def check_speaker(speaker):
    if not re.fullmatch(r"SPK\d{3}", speaker or ""):
        raise ValueError("Use an anonymous speaker ID such as SPK001.")
    return speaker


def prompts(language):
    path = config.DATASET / "prompts" / f"{language}.txt"
    if language not in LANGUAGES or not path.exists():
        return []
    return [x.strip() for x in path.read_text("utf-8").splitlines()
            if x.strip()]


def add(source, speaker, transcript, language, recording_type):
    check_speaker(speaker)
    transcript = " ".join(transcript.split())
    if not transcript or language not in LANGUAGES:
        raise ValueError("A transcript and a language are required.")
    if recording_type not in ("electrolarynx", "simulated_el", "laryngeal"):
        raise ValueError("Unknown recording type.")
    audio = normalize(load_audio(source))
    relative = f"raw_audio/{speaker}/{uuid.uuid4().hex}.wav"
    target = config.DATASET / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(wav_bytes(audio))
    with _lock:
        write(rows() + [dict(zip(FIELDS, [
            relative, speaker, transcript, language, config.SAMPLE_RATE,
            recording_type]))])
    return relative


def delete_speaker(speaker):
    check_speaker(speaker)
    with _lock:
        keep, gone = [], []
        for row in rows():
            (gone if row["speaker_id"] == speaker else keep).append(row)
        for folder in ("raw_audio", "processed_audio"):
            for f in (config.DATASET / folder / speaker).glob("*.wav"):
                f.unlink()
        write(keep)
        # Splits list the deleted files, so clear them too.
        for f in (config.DATASET / "splits").glob("*/metadata.csv"):
            f.unlink()
    return len(gone)
