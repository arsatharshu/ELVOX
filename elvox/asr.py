import threading

import numpy as np

import config
from elvox.languages import LANGUAGES

_lock = threading.Lock()
_engine = None


def _result(text, language, words):
    probs = [w["probability"] for w in words]
    return {
        "text": " ".join(text.split()),
        "language": language,
        "words": words,
        "confidence": round(float(np.mean(probs)), 3) if probs else None,
    }


class WhisperASR:
    def __init__(self):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(
            config.ASR_MODEL, device=config.ASR_DEVICE,
            compute_type=config.ASR_COMPUTE,
            download_root=str(config.MODELS / "whisper"))

    def detect(self, audio):
        """Best guess among the languages the app supports."""
        if not self.model.model.is_multilingual:
            return "en"
        probs = self.model.detect_language(audio)[2]
        return max((p for p in probs if p[0] in LANGUAGES),
                   key=lambda p: p[1])[0]

    def transcribe(self, audio, language=None):
        language = language or self.detect(audio)
        segments, info = self.model.transcribe(
            audio, language=language, beam_size=5, word_timestamps=True,
            condition_on_previous_text=False, vad_filter=False)
        text, words = [], []
        for seg in segments:
            # Skip the text Whisper tends to invent over noise.
            if seg.no_speech_prob > 0.6 and seg.avg_logprob < -1.0:
                continue
            text.append(seg.text.strip())
            words += [{"word": w.word.strip(),
                       "probability": round(float(w.probability), 3)}
                      for w in (seg.words or [])]
        return _result(" ".join(text), language or info.language, words)


class Wav2Vec2ASR:
    """CTC decoding. Each model folder covers the languages it was trained on."""

    def __init__(self):
        import torch
        from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        self.torch = torch
        self.processor = Wav2Vec2Processor.from_pretrained(config.ASR_MODEL)
        self.model = Wav2Vec2ForCTC.from_pretrained(config.ASR_MODEL).eval()

    def transcribe(self, audio, language=None):
        inputs = self.processor(audio, sampling_rate=config.SAMPLE_RATE,
                                return_tensors="pt")
        with self.torch.no_grad():
            logits = self.model(inputs.input_values).logits[0]
        probs = logits.softmax(-1).max(-1)
        ids = probs.indices
        out = self.processor.tokenizer.decode(ids, output_word_offsets=True)
        blank = self.processor.tokenizer.pad_token_id
        words = []
        for w in out.word_offsets:
            a, b = w["start_offset"], w["end_offset"]
            voiced = probs.values[a:b][ids[a:b] != blank]
            score = float(voiced.mean()) if voiced.numel() else 0.0
            words.append({"word": w["word"], "probability": round(score, 3)})
        return _result(out.text, language or "unknown", words)


def get_engine():
    global _engine
    with _lock:
        if _engine is None:
            cls = Wav2Vec2ASR if config.ASR_ENGINE == "wav2vec2" else WhisperASR
            try:
                _engine = cls()
            except Exception as exc:
                raise RuntimeError(
                    "The speech recognition model is not available. Run "
                    "'python scripts/download_models.py' with internet "
                    f"access. Details: {exc}") from exc
    return _engine


def transcribe(audio, language=None):
    if audio.size == 0:
        return _result("", language or "unknown", [])
    engine = get_engine()
    with _lock:
        return engine.transcribe(audio, language)
