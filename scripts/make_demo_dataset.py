
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.signal import istft, stft

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from elvox.audio import load_audio, normalize, wav_bytes  # noqa: E402
from elvox.dataset import FIELDS, prompts  # noqa: E402
from elvox.languages import LANGUAGES  # noqa: E402

# Synthetic speakers: (id, eSpeak variant, buzz pitch in Hz, words per minute)
SPEAKERS = [("SYN001", "m1", 75, 130), ("SYN002", "m3", 95, 145),
            ("SYN003", "f2", 130, 135)]


def electrolarynx_like(audio, pitch):
    """Keep the vocal-tract envelope, replace the source with a fixed buzz."""
    rate = config.SAMPLE_RATE
    _, _, spec = stft(audio, rate, nperseg=512, noverlap=384)
    cep = np.fft.irfft(np.log(np.abs(spec) + 1e-6), axis=0)
    cep[30:-30] = 0
    envelope = np.exp(np.fft.rfft(cep, axis=0).real)
    buzz = np.zeros(audio.size, np.float32)
    buzz[:: int(rate / pitch)] = 1.0
    _, _, source = stft(buzz, rate, nperseg=512, noverlap=384)
    source /= np.sqrt(np.mean(np.abs(source) ** 2)) + 1e-9
    n = min(envelope.shape[1], source.shape[1])
    _, out = istft(envelope[:, :n] * source[:, :n], rate, nperseg=512,
                   noverlap=384)
    out = normalize(out[: audio.size].astype(np.float32), 0.8)
    leak = buzz * 0.03  # device noise heard directly
    return normalize(out + leak[: out.size], 0.8)


def main():
    espeak = shutil.which("espeak-ng")
    if not espeak:
        sys.exit("Install eSpeak NG first: https://github.com/espeak-ng/espeak-ng/releases")
    root = config.DATASET / "demo_synthetic"
    rows = []
    for language in ("en", "hi", "kn", "ta", "es"):
        for speaker, variant, pitch, speed in SPEAKERS:
            folder = root / "audio" / speaker
            folder.mkdir(parents=True, exist_ok=True)
            for i, text in enumerate(prompts(language)[:12]):
                with tempfile.TemporaryDirectory() as tmp:
                    raw = Path(tmp) / "a.wav"
                    voice = f"{LANGUAGES[language][4]}+{variant}"
                    subprocess.run([espeak, "-v", voice, "-s", str(speed),
                                    "-w", str(raw), "--stdin"],
                                   input=text.encode("utf-8"), check=True)
                    audio = load_audio(raw)
                name = f"{language}_{i:02d}.wav"
                (folder / name).write_bytes(
                    wav_bytes(electrolarynx_like(audio, pitch)))
                rows.append(dict(zip(FIELDS, [
                    f"audio/{speaker}/{name}", speaker, text, language,
                    config.SAMPLE_RATE, "synthetic"])))
    with open(root / "metadata.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic clips to {root}")


if __name__ == "__main__":
    main()
