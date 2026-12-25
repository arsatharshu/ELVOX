# code: (name, NLLB code, MMS-TTS code or None, Piper locale prefix, eSpeak code)
LANGUAGES = {
    "en": ("English", "eng_Latn", "eng", "en_", "en"),
    "hi": ("Hindi", "hin_Deva", "hin", "hi_", "hi"),
    "kn": ("Kannada", "kan_Knda", "kan", "kn_", "kn"),
    "ta": ("Tamil", "tam_Taml", "tam", "ta_", "ta"),
    "te": ("Telugu", "tel_Telu", "tel", "te_", "te"),
    "ml": ("Malayalam", "mal_Mlym", "mal", "ml_", "ml"),
    "mr": ("Marathi", "mar_Deva", "mar", "mr_", "mr"),
    "bn": ("Bengali", "ben_Beng", "ben", "bn_", "bn"),
    "es": ("Spanish", "spa_Latn", "spa", "es_", "es"),
    "fr": ("French", "fra_Latn", "fra", "fr_", "fr-fr"),
    "de": ("German", "deu_Latn", "deu", "de_", "de"),
    "pt": ("Portuguese", "por_Latn", "por", "pt_", "pt"),
    "ar": ("Arabic", "arb_Arab", "ara", "ar_", "ar"),
    "ru": ("Russian", "rus_Cyrl", "rus", "ru_", "ru"),
    "ja": ("Japanese", "jpn_Jpan", None, "ja_", "ja"),
    "zh": ("Chinese", "zho_Hans", None, "zh_", "cmn"),
}


def names():
    return {k: v[0] for k, v in LANGUAGES.items()}
