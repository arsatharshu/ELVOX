"""Download the models once, with progress bars. Needs internet.

  python scripts/download_models.py                       # English + Hindi + Kannada
  python scripts/download_models.py --languages en ta es
  python scripts/download_models.py --translation         # adds NLLB (~2.5 GB)
"""
import argparse
import json
import os
import sys
from pathlib import Path

# Must be set before huggingface_hub is imported.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from elvox.languages import LANGUAGES  # noqa: E402

PIPER_REPO = "rhasspy/piper-voices"
WHISPER_FILES = ["config.json", "preprocessor_config.json", "model.bin",
                 "tokenizer.json", "vocabulary.*"]


def whisper_model():
    from huggingface_hub import snapshot_download
    if Path(config.ASR_MODEL).is_dir():
        print("  Using local model folder.")
        return
    snapshot_download(f"Systran/faster-whisper-{config.ASR_MODEL}",
                      cache_dir=str(config.MODELS / "whisper"),
                      allow_patterns=WHISPER_FILES)


def piper_voice(language):
    from huggingface_hub import hf_hub_download
    index = json.loads(Path(hf_hub_download(PIPER_REPO, "voices.json"))
                       .read_text("utf-8"))
    prefix = LANGUAGES[language][3]
    matches = sorted(k for k in index if k.startswith(prefix))
    if not matches:
        return False
    preferred = [k for k in matches if k.endswith("-medium")] or matches
    us = [k for k in preferred if k.startswith("en_US-lessac")]
    key = (us or preferred)[0]
    target = config.MODELS / "piper"
    target.mkdir(parents=True, exist_ok=True)
    for name in index[key]["files"]:
        if name.endswith((".onnx", ".onnx.json", "MODEL_CARD")):
            source = Path(hf_hub_download(PIPER_REPO, name))
            out = source.name if "MODEL_CARD" not in name else key + ".MODEL_CARD"
            (target / out).write_bytes(source.read_bytes())
    print(f"  Piper voice: {key}")
    return True


def mms_voice(language):
    from huggingface_hub import snapshot_download
    code = LANGUAGES[language][2]
    if not code:
        print(f"  No standard voice is available for {language}.")
        return
    snapshot_download(f"facebook/mms-tts-{code}",
                      local_dir=config.MODELS / "mms" / code,
                      ignore_patterns=["*.bin"])
    print(f"  MMS voice: {code} (non-commercial licence)")


def overall(done, total):
    """Text bar showing how many downloads are finished."""
    filled = int(30 * done / total)
    print(f"\nOVERALL [{'#' * filled}{'-' * (30 - filled)}] "
          f"{100 * done // total}%  ({done} of {total} finished)", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--languages", nargs="+", default=["en", "hi", "kn"],
                        choices=list(LANGUAGES))
    parser.add_argument("--translation", action="store_true")
    parser.add_argument("--skip-asr", action="store_true")
    args = parser.parse_args()

    tasks = []
    if not args.skip_asr and config.ASR_ENGINE == "whisper":
        tasks.append((f"Speech recognition model: {config.ASR_MODEL}",
                      whisper_model))
    for code in args.languages:
        tasks.append((f"Voice for {LANGUAGES[code][0]}",
                      lambda c=code: piper_voice(c) or mms_voice(c)))
    if args.translation:
        def translation_model():
            from huggingface_hub import snapshot_download
            snapshot_download("facebook/nllb-200-distilled-600M",
                              local_dir=config.MODELS / "nllb")
        tasks.append(("Translation model", translation_model))

    failed = []
    for number, (label, action) in enumerate(tasks, start=1):
        overall(number - 1, len(tasks))
        print(f"[{number}/{len(tasks)}] Downloading {label} ...", flush=True)
        try:
            action()
            print("  DONE", flush=True)
        except Exception as exc:
            failed.append(label)
            print(f"  FAILED: {exc}", flush=True)

    overall(len(tasks) - len(failed), len(tasks))
    if failed:
        sys.exit("Some downloads failed: " + "; ".join(failed))
    print("All requested models are ready.")


if __name__ == "__main__":
    main()