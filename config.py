import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv("ELVOX_DATA", BASE / "data"))
UPLOADS = DATA / "uploads"
GENERATED = DATA / "generated"
DB_PATH = DATA / "elvox.db"
MODELS = Path(os.getenv("ELVOX_MODELS", BASE / "models"))
DATASET = Path(os.getenv("ELVOX_DATASET", BASE / "dataset"))

SAMPLE_RATE = 16000
MAX_UPLOAD_MB = int(os.getenv("ELVOX_MAX_UPLOAD_MB", "25"))
MAX_AUDIO_SECONDS = int(os.getenv("ELVOX_MAX_SECONDS", "600"))
ALLOWED_EXT = {".wav", ".mp3", ".m4a"}

# ASR: "whisper" (baseline) or "wav2vec2" (your fine-tuned CTC model folder)
ASR_ENGINE = os.getenv("ELVOX_ASR_ENGINE", "whisper")
# Whisper size ("base", "small", "medium") or a converted fine-tuned model folder
ASR_MODEL = os.getenv("ELVOX_ASR_MODEL", "small")
ASR_DEVICE = os.getenv("ELVOX_DEVICE", "cpu")
ASR_COMPUTE = os.getenv("ELVOX_COMPUTE", "int8")
UNCERTAIN_BELOW = 0.55
