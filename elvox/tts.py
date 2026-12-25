import json
import threading
import wave

import numpy as np

import config
from elvox.audio import wav_bytes
from elvox.languages import LANGUAGES

_lock = threading.Lock()
_cache = {}
PIPER_DIR = config.MODELS / "piper"
MMS_DIR = config.MODELS / "mms"


def voices():
    """Voices installed on this computer."""
    found = []
    for model in sorted(PIPER_DIR.glob("*.onnx")):
        lang = model.name.split("_")[0]
        if model.with_name(model.name + ".json").exists() and lang in LANGUAGES:
            found.append({"id": f"piper:{model.stem}", "language": lang,
                          "name": f"{model.stem} (Piper)"})
    for code, info in LANGUAGES.items():
        if info[2] and (MMS_DIR / info[2] / "config.json").exists():
            found.append({"id": f"mms:{info[2]}", "language": code,
                          "name": f"{info[0]} standard voice (MMS)"})
    return found


def _piper(name, text, path, speed):
    from piper_tts import PiperVoice, SynthesisConfig
    if name not in _cache:
        _cache[name] = PiperVoice.load(PIPER_DIR / f"{name}.onnx")
    with wave.open(str(path), "wb") as out:
        _cache[name].synthesize_wav(
            text, out, syn_config=SynthesisConfig(length_scale=1.0 / speed))


def _mms(code, text, path, speed):
    try:
        import torch
        from transformers import AutoTokenizer, VitsModel
    except ImportError as exc:
        raise RuntimeError("This voice needs: pip install -r "
                           "requirements-optional.txt") from exc
    key = "mms-" + code
    if key not in _cache:
        folder = MMS_DIR / code
        _cache[key] = (AutoTokenizer.from_pretrained(folder),
                       VitsModel.from_pretrained(folder).eval())
    tokenizer, model = _cache[key]
    if tokenizer.is_uroman:
        raise RuntimeError("This voice needs romanised input and is not "
                           "supported. Choose a Piper voice.")
    inputs = tokenizer(text, return_tensors="pt")
    if inputs["input_ids"].shape[-1] == 0:
        raise ValueError("This voice cannot read the text. Check that the "
                         "voice language matches the text.")
    model.speaking_rate = speed
    with torch.no_grad():
        audio = model(**inputs).waveform[0].numpy()
    top = float(np.max(np.abs(audio))) or 1.0
    path.write_bytes(wav_bytes(audio / max(top, 1.0),
                               model.config.sampling_rate))


def synthesize(text, path, language="en", voice=None, speed=1.0):
    """Write speech to `path` and return the voice used."""
    installed = voices()
    matching = [v for v in installed if v["language"] == language]
    chosen = next((v for v in matching if v["id"] == voice),
                  matching[0] if matching else None)
    if chosen is None:
        label = LANGUAGES.get(language, (language,))[0]
        raise RuntimeError(
            f"No {label} voice is installed. Run: python "
            f"scripts/download_models.py --languages {language}")
    speed = min(2.0, max(0.5, float(speed)))
    kind, name = chosen["id"].split(":", 1)
    with _lock:
        (_piper if kind == "piper" else _mms)(name, text, path, speed)
    return chosen["id"]
