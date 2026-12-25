# ELVox AI

Electrolaryngeal speech to text, then to a standard synthetic voice. Live microphone and
file upload, multiple languages, optional translation, history, and tools to build your own
dataset and fine-tune recognition.

**Research prototype. Not clinically validated. Its accuracy on real electrolarynx speech
has not been measured.** Always check the text before relying on it.

## Install (Windows)

1. Install **Python 3.11** (64-bit) from python.org. Tick "Add python.exe to PATH".
2. Unzip this folder, for example to `C:\ELVox-AI`.
3. Double-click `setup.bat`. It needs internet and downloads several GB; it can take a while.
4. Double-click `run.bat`, then open <http://localhost:5000>.
5. Open **Settings & privacy**, tick consent, and press **Save settings**.

FFmpeg does not need a separate install (the PyAV package includes it).

## Install (macOS / Linux)

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-optional.txt
python scripts/download_models.py --languages en hi kn
python app.py
```

## Visual Studio Code

Open the folder, install the Python extension, run `Python: Select Interpreter` and choose
`.venv`. Then run `app.py`.

## Models and languages

| Task | Model | Notes |
|---|---|---|
| Recognition | Whisper `small` (faster-whisper) | Baseline only, not trained on electrolarynx speech |
| Voice | Piper | Used where a Piper voice exists for the language |
| Voice fallback | Meta MMS (VITS) | For example Kannada. Non-commercial licence (CC BY-NC 4.0) |
| Translation | NLLB-200 600M | Optional, about 2.5 GB, non-commercial licence |
| Speech detection | Silero, then loudness | Loudness is used if Silero finds nothing |

Recognition menu: English, Hindi, Kannada, Tamil, Telugu, Malayalam, Marathi, Bengali,
Spanish, French, German, Portuguese, Arabic, Russian, Japanese, Chinese. Voice availability
differs by language (there is no Japanese voice here).

Add languages: `python scripts/download_models.py --languages ta te es`
Add translation: `python scripts/download_models.py --translation`, then enable it in Settings.
Activate `.venv` first (`.venv\Scripts\activate` on Windows).
Check each voice's licence (`models/piper/*.MODEL_CARD`) before commercial use.

## Settings by environment variable

| Variable | Default | Meaning |
|---|---|---|
| `ELVOX_ASR_MODEL` | `small` | `base` is faster, `medium` is larger, or a fine-tuned model folder |
| `ELVOX_ASR_ENGINE` | `whisper` | or `wav2vec2` |
| `ELVOX_DEVICE` / `ELVOX_COMPUTE` | `cpu` / `int8` | `cuda` / `float16` with an NVIDIA GPU |
| `PORT` | `5000` | Web port |

## Problems

- **"Speech recognition model is not available"**: run `python scripts/download_models.py`.
- **"No ... voice is installed"**: run it with `--languages <code>`.
- **Microphone does not work**: use `http://localhost:5000` and allow the microphone.
- **Slow**: set `ELVOX_ASR_MODEL=base` (then download models again). Accuracy may drop.
- **Setup fails on `py -3.11`**: Python 3.11 is not installed.

See `docs/` for the user manual, dataset guide, project documentation and test report.
