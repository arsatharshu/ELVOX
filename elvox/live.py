
import json
import time
import uuid

import numpy as np
from simple_websocket import ConnectionClosed

import config
from elvox import asr, audio, db
from elvox.languages import LANGUAGES
from elvox.textproc import tidy

SR = config.SAMPLE_RATE
END_SILENCE = 0.8      # seconds of quiet that finish a sentence
MAX_SEGMENT = 15       # force a result for very long sentences
PARTIAL_EVERY = 1.5    # seconds of new audio between live previews


class LiveSession:
    def __init__(self, ws, prefs):
        self.ws, self.prefs = ws, prefs
        self.language = None
        self.buffer = np.zeros(0, np.float32)
        self.arrivals = []           # (samples in buffer, time received)
        self.since_partial = 0
        self.texts, self.words, self.kept = [], [], []
        self.total = 0
        self.language_seen = "en"

    def send(self, **message):
        self.ws.send(json.dumps(message))

    def add(self, data):
        chunk = np.frombuffer(data[: len(data) // 2 * 2], "<i2")
        chunk = chunk.astype(np.float32) / 32768
        self.buffer = np.concatenate([self.buffer, chunk])
        self.arrivals.append((self.buffer.size, time.time()))
        self.since_partial += chunk.size
        self.total += chunk.size

    def recognise(self, clip):
        clip = audio.normalize(clip)
        if self.prefs["noise_reduction"]:
            clip = audio.normalize(audio.denoise(clip))
        out = asr.transcribe(clip, self.language)
        out["text"] = tidy(out["text"], out["language"])
        return out

    def reset(self):
        self.buffer = np.zeros(0, np.float32)
        self.arrivals, self.since_partial = [], 0

    def step(self, force=False):
        if self.buffer.size < SR // 3:
            return
        loud = float(np.max(np.abs(self.buffer))) > 0.02
        segments = audio.speech_segments(
            audio.normalize(self.buffer), self.prefs["vad"],
            END_SILENCE) if loud else []
        if not segments:
            # Keep one second of context and discard older silence.
            if self.buffer.size > SR * 2:
                self.buffer = self.buffer[-SR:]
                self.arrivals, self.since_partial = [], 0
            return
        end = segments[-1][1]
        quiet = (self.buffer.size - end) / SR
        if force or quiet >= END_SILENCE or self.buffer.size > SR * MAX_SEGMENT:
            spoke = next((t for n, t in self.arrivals if n >= end), time.time())
            clip = self.buffer[max(0, segments[0][0] - SR // 4): end + SR // 4]
            out = self.recognise(clip)
            self.kept.append(clip)
            self.reset()
            if out["text"]:
                self.texts.append(out["text"])
                self.words += out["words"]
                self.language_seen = out["language"]
                self.send(type="final", text=out["text"], words=out["words"],
                          language=out["language"],
                          latency=round(time.time() - spoke, 2))
        elif self.since_partial >= SR * PARTIAL_EVERY:
            self.since_partial = 0
            self.send(type="partial", text=self.recognise(self.buffer)["text"])

    def save(self):
        if not self.texts:
            return None
        name = None
        if self.prefs["keep_audio"]:
            name = uuid.uuid4().hex + ".wav"
            (config.UPLOADS / name).write_bytes(
                audio.wav_bytes(np.concatenate(self.kept)))
        probs = [w["probability"] for w in self.words]
        return db.add(
            kind="live", filename="Live recording", audio=name,
            text=" ".join(self.texts), language=self.language_seen,
            words=json.dumps(self.words), status="done",
            confidence=round(float(np.mean(probs)), 3) if probs else None,
            seconds=round(sum(c.size for c in self.kept) / SR, 2))

    def run(self):
        try:
            while True:
                message = self.ws.receive()
                stop = False
                # Drain the queue first so recognition never falls far behind.
                while message is not None:
                    if isinstance(message, bytes):
                        self.add(message)
                    else:
                        command = json.loads(message)
                        if command.get("type") == "start":
                            code = command.get("language")
                            self.language = code if code in LANGUAGES else None
                        elif command.get("type") == "stop":
                            stop = True
                            break
                    if self.buffer.size > SR * MAX_SEGMENT:
                        break
                    message = self.ws.receive(timeout=0)
                self.step(force=stop)
                if stop or self.total > SR * config.MAX_AUDIO_SECONDS:
                    self.send(type="done", id=self.save())
                    # Let the browser close first, so it gets a clean close.
                    self.ws.receive(timeout=5)
                    return
        except ConnectionClosed:
            return
        except (ValueError, RuntimeError) as exc:
            self.send(type="error", message=str(exc))
