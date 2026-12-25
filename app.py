import json
import os
import socket
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

from flask import (Flask, abort, jsonify, render_template, request,
                   send_file)
from flask_sock import Sock
from simple_websocket import ConnectionClosed

import config
from elvox import asr, audio, dataset, db, translate, tts
from elvox.languages import LANGUAGES, names
from elvox.live import LiveSession
from elvox.textproc import tidy

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
app.config["SOCK_SERVER_OPTIONS"] = {"max_message_size": 1_000_000}
sock = Sock(app)
db.init()

PAGES = {"/": "index", "/dashboard": "dashboard", "/live": "live",
         "/upload": "upload", "/voice": "voice", "/history": "history",
         "/settings": "settings", "/dataset": "dataset"}


def local_hosts():
    extra = os.getenv("ELVOX_ALLOWED_HOSTS", "")
    return {"127.0.0.1", "localhost", *filter(None, extra.split(","))}


@app.before_request
def guard():
    # Stops other websites from reaching this local app through the browser.
    if request.host.split(":")[0] not in local_hosts():
        abort(403)
    if request.method not in ("GET", "HEAD") and \
            request.headers.get("X-ELVox") != "1":
        abort(403)


@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; media-src 'self' blob:; connect-src 'self' "
        f"ws://{request.host} wss://{request.host}")
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(ValueError)
def bad_input(exc):
    return jsonify(error=str(exc)), 400


@app.errorhandler(RuntimeError)
def unavailable(exc):
    return jsonify(error=str(exc)), 503


@app.errorhandler(413)
def too_large(_):
    return jsonify(error=f"File is larger than {config.MAX_UPLOAD_MB} MB."), 413


def page(name, **extra):
    return render_template(f"{name}.html", page=name, languages=names(),
                           **extra)


for url, template in PAGES.items():
    app.add_url_rule(url, "page_" + template, lambda t=template: page(t))


@app.get("/result/<int:record_id>")
def result(record_id):
    if not db.get(record_id):
        abort(404)
    return page("result", record_id=record_id)


def need_consent():
    if not db.settings()["consent"]:
        abort(app.response_class(
            json.dumps({"error": "Please accept the consent statement in "
                                 "Settings first."}),
            status=403, mimetype="application/json"))


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Invalid request.")
    return data


def record_or_404(record_id):
    item = db.get(record_id)
    if not item:
        abort(404)
    return item


def public(item):
    return {**item, "audio": bool(item["audio"]),
            "generated": bool(item["generated"])}


@app.get("/api/status")
def status():
    return jsonify(voices=tts.voices(), translation=translate.available(),
                   settings=db.settings(), asr=config.ASR_MODEL,
                   total=db.count())


@app.post("/api/settings")
def set_settings():
    db.save_settings(body())
    return jsonify(db.settings())


def recognise(record_id, path):
    prefs = db.settings()
    started = time.perf_counter()
    try:
        raw = audio.load_audio(path)
        seconds = raw.size / config.SAMPLE_RATE
        if seconds > config.MAX_AUDIO_SECONDS:
            raise ValueError("The recording is too long.")
        clean = audio.preprocess(raw, prefs["noise_reduction"], prefs["vad"])
        if clean.size == 0:
            raise ValueError("No speech was detected in this recording.")
        record = db.get(record_id)
        chosen = record["language"]
        out = asr.transcribe(clean, chosen if chosen in LANGUAGES else None)
        db.update(record_id, text=tidy(out["text"], out["language"]),
                  language=out["language"], words=json.dumps(out["words"]),
                  confidence=out["confidence"], seconds=round(seconds, 2),
                  processing=round(time.perf_counter() - started, 2),
                  status="done" if out["text"] else "no speech recognised",
                  error=None)
    except (ValueError, RuntimeError) as exc:
        db.update(record_id, status="error", error=str(exc))
        raise


@app.post("/api/upload")
def upload():
    need_consent()
    file = request.files.get("audio")
    if not file or not file.filename:
        raise ValueError("Choose an audio file.")
    ext = Path(file.filename).suffix.lower()
    if ext not in config.ALLOWED_EXT:
        raise ValueError("Only WAV, MP3 and M4A files are accepted.")
    stored = uuid.uuid4().hex + ext
    path = config.UPLOADS / stored
    file.save(path)
    try:
        audio.load_audio(path)
    except ValueError:
        path.unlink(missing_ok=True)
        raise
    language = request.form.get("language", "auto")
    record_id = db.add(kind="upload", filename=Path(file.filename).name[:120],
                       audio=stored, language=language, status="processing")
    try:
        recognise(record_id, path)
    finally:
        if not db.settings()["keep_audio"]:
            path.unlink(missing_ok=True)
            db.update(record_id, audio=None)
    return jsonify(id=record_id)


@app.post("/api/records/<int:record_id>/retry")
def retry(record_id):
    need_consent()
    item = record_or_404(record_id)
    if not item["audio"]:
        raise ValueError("The original audio was not kept.")
    language = body().get("language")
    if language in LANGUAGES or language == "auto":
        db.update(record_id, language=language)
    recognise(record_id, config.UPLOADS / item["audio"])
    return jsonify(public(db.get(record_id)))


@app.get("/api/records")
def records():
    return jsonify([public(r) for r in db.recent()])


@app.get("/api/records/<int:record_id>")
def one(record_id):
    return jsonify(public(record_or_404(record_id)))


@app.patch("/api/records/<int:record_id>")
def edit(record_id):
    record_or_404(record_id)
    db.update(record_id, text=str(body().get("text", ""))[:20000])
    return jsonify(ok=True)


def delete_files(item):
    for folder, name in ((config.UPLOADS, item["audio"]),
                         (config.GENERATED, item["generated"])):
        if name:
            (folder / name).unlink(missing_ok=True)


@app.delete("/api/records/<int:record_id>")
def delete(record_id):
    delete_files(record_or_404(record_id))
    db.remove(record_id)
    return jsonify(ok=True)


@app.delete("/api/records")
def delete_all():
    for folder in (config.UPLOADS, config.GENERATED):
        for f in folder.iterdir():
            f.unlink()
    for item in db.recent(1_000_000):
        db.remove(item["id"])
    return jsonify(ok=True)


@app.post("/api/speak")
def speak():
    need_consent()
    data = body()
    text = str(data.get("text", "")).strip()
    if not text or len(text) > 3000:
        raise ValueError("Enter between 1 and 3000 characters.")
    language = data.get("language", "en")
    if language not in LANGUAGES:
        raise ValueError("Choose the language of the text.")
    record = db.get(data["record_id"]) if data.get("record_id") else None
    name = uuid.uuid4().hex + ".wav"
    try:
        speed = float(data.get("speed", 1.0))
    except (TypeError, ValueError):
        raise ValueError("Invalid speed.")
    started = time.perf_counter()
    try:
        tts.synthesize(text, config.GENERATED / name, language,
                       data.get("voice"), speed)
    except Exception:
        (config.GENERATED / name).unlink(missing_ok=True)
        raise
    if record:
        if record["generated"]:
            (config.GENERATED / record["generated"]).unlink(missing_ok=True)
        db.update(record["id"], generated=name)
    else:
        db.add(kind="voice", filename="Typed text", text=text,
               language=language, generated=name, status="done")
    return jsonify(url=f"/media/generated/{name}",
                   seconds=round(time.perf_counter() - started, 2))


@app.post("/api/translate")
def do_translate():
    need_consent()
    if not db.settings()["translation_enabled"]:
        raise ValueError("Translation is turned off. Enable it in Settings.")
    data = body()
    text = str(data.get("text", "")).strip()[:3000]
    if not text:
        raise ValueError("There is no text to translate.")
    out = translate.translate(text, data.get("source"), data.get("target"))
    if data.get("record_id") and db.get(data["record_id"]):
        db.update(data["record_id"], translation=out, target=data["target"])
    return jsonify(text=out)


@app.get("/media/<int:record_id>/<any(audio,generated):kind>")
def record_media(record_id, kind):
    item = record_or_404(record_id)
    folder = config.UPLOADS if kind == "audio" else config.GENERATED
    if not item[kind] or not (folder / item[kind]).exists():
        abort(404)
    return send_file(folder / item[kind],
                     as_attachment="download" in request.args,
                     download_name=f"elvox-{record_id}-{kind}"
                                   f"{Path(item[kind]).suffix}")


@app.get("/media/generated/<name>")
def generated(name):
    path = config.GENERATED / Path(name).name
    if not path.is_file():
        abort(404)
    return send_file(path, as_attachment="download" in request.args)


@app.get("/api/records/<int:record_id>/text")
def download_text(record_id):
    item = record_or_404(record_id)
    return app.response_class(item["text"], mimetype="text/plain; charset=utf-8",
                              headers={"Content-Disposition":
                                       f"attachment; filename=elvox-{record_id}.txt"})


@app.get("/api/dataset")
def dataset_info():
    counts = {}
    for row in dataset.rows():
        counts[row["speaker_id"]] = counts.get(row["speaker_id"], 0) + 1
    done = [r["transcript"] for r in dataset.rows()
            if r["speaker_id"] == request.args.get("speaker")]
    return jsonify(counts=counts, done=done,
                   prompts=dataset.prompts(request.args.get("language", "en")))


@app.post("/api/dataset")
def dataset_add():
    if request.form.get("consent") != "yes":
        raise ValueError("Recording consent is required for the dataset.")
    file = request.files.get("audio")
    if not file:
        raise ValueError("No recording received.")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "clip"
        file.save(source)
        dataset.add(source, request.form.get("speaker"),
                    request.form.get("transcript", ""),
                    request.form.get("language"),
                    request.form.get("recording_type"))
    return jsonify(ok=True)


@app.delete("/api/dataset/<speaker>")
def dataset_delete(speaker):
    return jsonify(deleted=dataset.delete_speaker(speaker))


@sock.route("/ws/live")
def live(ws):
    origin = urlparse(request.headers.get("Origin", "")).netloc
    if origin != request.host:
        return
    if not db.settings()["consent"]:
        ws.send(json.dumps({"type": "error", "message":
                            "Accept the consent statement in Settings."}))
        return
    LiveSession(ws, db.settings()).run()
    raw = request.environ.get("werkzeug.socket")
    if raw is not None:
        # The development server would otherwise write an HTTP reply into the
        # finished WebSocket, which browsers report as a bad frame.
        try:
            ws.close()
        except ConnectionClosed:
            pass
        try:
            raw.shutdown(socket.SHUT_WR)
        except OSError:
            pass


if __name__ == "__main__":
    app.run(host=os.getenv("ELVOX_HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "5000")), threaded=True)
