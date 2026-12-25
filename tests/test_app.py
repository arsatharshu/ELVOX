
import io
import json
import os
import sys
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np
import pytest

TMP = Path(tempfile.mkdtemp())
os.environ["ELVOX_DATA"] = str(TMP / "data")
os.environ["ELVOX_DATASET"] = str(TMP / "dataset")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as web  # noqa: E402
from elvox import asr, audio, tts  # noqa: E402

HEAD = {"X-ELVox": "1"}


def tone(seconds=1.5):
    t = np.arange(int(16000 * seconds)) / 16000
    sound = 0.4 * np.sign(np.sin(2 * np.pi * 90 * t)) * (np.sin(2 * np.pi * 3 * t) > -0.5)
    return np.concatenate([np.zeros(8000), sound, np.zeros(16000)]).astype(np.float32)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(asr, "transcribe", lambda clip, language=None: {
        "text": "hello world", "language": language or "en",
        "words": [{"word": "hello", "probability": 0.9},
                  {"word": "world", "probability": 0.3}], "confidence": 0.6})

    def speak(text, path, language="en", voice=None, speed=1.0):
        path.write_bytes(audio.wav_bytes(tone(0.2)))

    monkeypatch.setattr(tts, "synthesize", speak)
    c = web.app.test_client()
    c.post("/api/settings", json={"consent": True}, headers=HEAD)
    yield c
    c.delete("/api/records", headers=HEAD)


def send(c, data, name="a.wav"):
    return c.post("/api/upload", headers=HEAD,
                  data={"audio": (io.BytesIO(data), name), "language": "en"})


def test_pages(client):
    for url in web.PAGES:
        assert client.get(url).status_code == 200, url


def test_upload_edit_speak_delete(client):
    r = send(client, audio.wav_bytes(tone()))
    assert r.status_code == 200, r.json
    rid = r.json["id"]
    assert client.get(f"/api/records/{rid}").json["text"] == "Hello world."
    assert client.get(f"/result/{rid}").status_code == 200
    client.patch(f"/api/records/{rid}", json={"text": "Edited"}, headers=HEAD)
    assert client.get(f"/api/records/{rid}/text").data == b"Edited"
    assert client.post("/api/speak", headers=HEAD, json={
        "text": "Edited", "language": "en", "record_id": rid}).status_code == 200
    assert client.get(f"/media/{rid}/generated").status_code == 200
    assert client.post(f"/api/records/{rid}/retry", headers=HEAD,
                       json={"language": "en"}).status_code == 200
    client.delete(f"/api/records/{rid}", headers=HEAD)
    assert client.get(f"/api/records/{rid}").status_code == 404
    assert not list((TMP / "data" / "uploads").iterdir())
    assert not list((TMP / "data" / "generated").iterdir())


def test_rejects_bad_input(client):
    assert send(client, b"not audio", "a.wav").status_code == 400
    assert send(client, b"x", "a.exe").status_code == 400
    silent = send(client, audio.wav_bytes(np.zeros(16000)))
    assert silent.status_code == 400
    assert client.post("/api/speak", json={"text": "hi"}).status_code == 403
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403


def test_consent_required(client):
    client.post("/api/settings", json={"consent": False}, headers=HEAD)
    assert send(client, audio.wav_bytes(tone())).status_code == 403


def test_translation_off_by_default(client):
    r = client.post("/api/translate", headers=HEAD,
                    json={"text": "hi", "source": "en", "target": "hi"})
    assert r.status_code == 400


def test_dataset_record_and_withdraw(client):
    form = {"speaker": "SPK001", "transcript": "test", "language": "en",
            "recording_type": "electrolarynx", "consent": "yes",
            "audio": (io.BytesIO(audio.wav_bytes(tone())), "clip")}
    assert client.post("/api/dataset", data=form, headers=HEAD).status_code == 200
    assert client.get("/api/dataset").json["counts"] == {"SPK001": 1}
    assert client.delete("/api/dataset/SPK001", headers=HEAD).json["deleted"] == 1
    assert client.delete("/api/dataset/..", headers=HEAD).status_code != 200


def test_live_websocket(client):
    from simple_websocket import Client
    from werkzeug.serving import make_server
    server = make_server("127.0.0.1", 0, web.app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_port}"
    ws = Client.connect(f"ws://{host}/ws/live", headers={"Origin": "http://127.0.0.1"})  # this client omits the port in Host
    ws.send(json.dumps({"type": "start", "language": "en"}))
    pcm = (tone() * 32767).astype("<i2").tobytes()
    for i in range(0, len(pcm), 3200):
        ws.send(pcm[i:i + 3200])
    ws.send(json.dumps({"type": "stop"}))
    seen = []
    while not seen or seen[-1]["type"] not in ("done", "error"):
        message = ws.receive(timeout=20)
        assert message, seen
        seen.append(json.loads(message))
    server.shutdown()
    assert any(m["type"] == "final" for m in seen), seen
    assert seen[-1]["type"] == "done" and seen[-1]["id"]
