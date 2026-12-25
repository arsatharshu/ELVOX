

def tidy(text, language="en"):
    text = " ".join(text.split())
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    if text[-1] not in ".?!।。？！؟":
        text += {"hi": "।", "bn": "।", "ja": "。", "zh": "。"}.get(language, ".")
    return text
