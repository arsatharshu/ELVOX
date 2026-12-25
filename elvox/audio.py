import io
import wave

import numpy as np
from faster_whisper.audio import decode_audio
from faster_whisper.vad import VadOptions, get_speech_timestamps
from scipy.signal import istft, stft

from config import SAMPLE_RATE


def load_audio(path):
    """Decode WAV/MP3/M4A to 16 kHz mono float32 (PyAV bundles FFmpeg)."""
    try:
        audio = decode_audio(str(path), sampling_rate=SAMPLE_RATE)
    except Exception as exc:
        raise ValueError("This file could not be decoded as audio.") from exc
    if audio.size < SAMPLE_RATE // 5:
        raise ValueError("The recording is too short.")
    return audio.astype(np.float32)


def normalize(audio, peak=0.95):
    if audio.size == 0:
        return audio
    audio = audio - float(np.mean(audio))
    top = float(np.max(np.abs(audio)))
    # Do not amplify near-silence into loud noise.
    return audio if top < 0.005 else (audio * (peak / top)).astype(np.float32)


def spectral_gate(audio, strength=1.5):
    """Simple stationary-noise reduction, used when DeepFilterNet is absent."""
    if audio.size < 2048:
        return audio
    _, _, spec = stft(audio, SAMPLE_RATE, nperseg=512)
    mag = np.abs(spec)
    noise = np.percentile(mag, 10, axis=1, keepdims=True)
    gain = np.clip(1 - strength * noise / (mag + 1e-9), 0.15, 1.0)
    _, out = istft(spec * gain, SAMPLE_RATE, nperseg=512)
    return out[: audio.size].astype(np.float32)


_deepfilter = None


def denoise(audio):
    """DeepFilterNet if installed, otherwise spectral gating."""
    global _deepfilter
    try:
        import torch
        from df.enhance import enhance, init_df
        from scipy.signal import resample_poly
    except ImportError:
        return spectral_gate(audio)
    if _deepfilter is None:
        _deepfilter = init_df()
    model, state, _ = _deepfilter
    wide = resample_poly(audio, 3, 1).astype(np.float32)  # 16 kHz -> 48 kHz
    clean = enhance(model, state, torch.from_numpy(wide)[None])[0].numpy()
    return resample_poly(clean, 1, 3).astype(np.float32)


def energy_segments(audio, frame=480, min_silence=0.6):
    """Loudness-based speech detection for voices Silero does not recognise."""
    n = audio.size // frame
    if n == 0:
        return []
    rms = np.sqrt(np.mean(audio[: n * frame].reshape(n, frame) ** 2, axis=1))
    floor = float(np.percentile(rms, 10))
    loud = float(np.percentile(rms, 95))
    threshold = max(0.01, min(floor * 3, loud * 0.5))
    segments = []
    gap = int(min_silence * SAMPLE_RATE)
    for i in np.flatnonzero(rms > threshold):
        start, end = int(i) * frame, (int(i) + 1) * frame
        if segments and start - segments[-1][1] <= gap:
            segments[-1][1] = end
        else:
            segments.append([start, end])
    return [(s, e) for s, e in segments if e - s >= SAMPLE_RATE * 0.12]


def speech_segments(audio, method="auto", min_silence=0.6):
    """Return [(start, end)] in samples. 'auto' = Silero, then loudness."""
    if method in ("auto", "silero"):
        options = VadOptions(min_silence_duration_ms=int(min_silence * 1000),
                             speech_pad_ms=100)
        found = [(t["start"], t["end"])
                 for t in get_speech_timestamps(audio, options)]
        if found or method == "silero":
            return found
    return energy_segments(audio, min_silence=min_silence)


def preprocess(audio, noise_reduction=False, vad="auto"):
    """Full pipeline. Returns trimmed audio, or an empty array if silent."""
    if audio.size == 0 or float(np.max(np.abs(audio))) < 0.005:
        return np.zeros(0, dtype=np.float32)
    audio = normalize(audio)
    if noise_reduction:
        audio = normalize(denoise(audio))
    segments = speech_segments(audio, vad)
    if not segments:
        return np.zeros(0, dtype=np.float32)
    pad = SAMPLE_RATE // 4
    return audio[max(0, segments[0][0] - pad): segments[-1][1] + pad]


def wav_bytes(audio, rate=SAMPLE_RATE):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()
