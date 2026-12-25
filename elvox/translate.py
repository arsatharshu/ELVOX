import threading

import config
from elvox.languages import LANGUAGES

_lock = threading.Lock()
_model = None
FOLDER = config.MODELS / "nllb"


def available():
    return (FOLDER / "config.json").exists()


def translate(text, source, target):
    global _model
    if source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError("Unsupported language.")
    if source == target:
        return text
    if not available():
        raise RuntimeError("Translation model not installed. Run: python "
                           "scripts/download_models.py --translation")
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError("Translation needs: pip install -r "
                           "requirements-optional.txt") from exc
    with _lock:
        if _model is None:
            _model = (AutoTokenizer.from_pretrained(FOLDER),
                      AutoModelForSeq2SeqLM.from_pretrained(FOLDER).eval())
        tokenizer, model = _model
        tokenizer.src_lang = LANGUAGES[source][1]
        target_id = tokenizer.convert_tokens_to_ids(LANGUAGES[target][1])
        inputs = tokenizer(text, return_tensors="pt", truncation=True,
                           max_length=512)
        out = model.generate(**inputs, forced_bos_token_id=target_id,
                             max_length=512)
        return tokenizer.batch_decode(out, skip_special_tokens=True)[0]
