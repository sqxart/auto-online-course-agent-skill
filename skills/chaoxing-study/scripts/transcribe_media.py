"""Transcribe a local lecture with a cached faster-whisper model and reuse its cues."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

TIMELINE = "media-pts-v1"


def publish_new(path, data):
    """Publish a complete file without replacing a concurrent writer's result."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(data)
        if os.name == "nt":
            os.rename(temp, path)  # On Windows rename refuses an existing destination.
        else:
            os.link(temp, path)
    except FileExistsError:
        pass
    finally:
        temp.unlink(missing_ok=True)


def timestamp(milliseconds):
    seconds, ms = divmod(milliseconds, 1000)
    minutes, sec = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02}:{minute:02}:{sec:02},{ms:03}"


def render(cues, suffix):
    if suffix == ".txt":
        return "\n".join(cue["text"] for cue in cues) + "\n"
    blocks = [f'{i}\n{timestamp(c["start_ms"])} --> {timestamp(c["end_ms"])}\n{c["text"]}\n'
              for i, c in enumerate(cues, 1)]
    return "\n".join(blocks)


def decode_media_audio(source):
    """Return mono 16 kHz floats whose sample zero is the media player's time zero."""
    # Restrict the demuxer to local media. A playlist must not fetch external segments.
    formats = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,w64,mp3,flac,ogg,aac,aiff,avi,asf,mpeg,mpegts,amr,flv,caf,au,ape,wv"
    # ffmpeg subtracts the input container's start time. Keep the audio PTS relative to
    # that origin, padding late starts and timestamp gaps with silence during resampling.
    command = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
               "-format_whitelist", formats, "-i", str(source.resolve()), "-map", "0:a:0",
               "-af", "aresample=16000:async=1:first_pts=0:min_hard_comp=0.01",
               "-ac", "1", "-f", "f32le", "pipe:1"]
    try:
        decoded = subprocess.run(command, capture_output=True)
    except FileNotFoundError as error:
        raise ValueError("ffmpeg is required on PATH to decode the input.") from error
    if decoded.returncode or not decoded.stdout:
        raise ValueError("ffmpeg could not decode an audio track from the local media file.")
    return decoded.stdout


def recognize(source, model_name, language, device, hotwords=None):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        from faster_whisper.utils import download_model
    except ImportError as error:
        raise ValueError("The selected Python needs faster-whisper and its dependencies.") from error

    folder = Path(model_name)
    if not folder.is_dir():
        try:
            folder = Path(download_model(model_name, local_files_only=True, use_auth_token=False))
        except OSError as error:
            raise ValueError("Model missing from local cache. Point --model at an installed CTranslate2 Whisper model.") from error
    if not (folder / "tokenizer.json").is_file():
        raise ValueError("The local model needs tokenizer.json. Choose a complete model directory.")
    audio = np.frombuffer(decode_media_audio(source), dtype="<f4")
    model = WhisperModel(str(folder), device=device, compute_type="int8" if device == "cpu" else "default",
                         local_files_only=True)
    segments, info = model.transcribe(audio, language=None if language == "auto" else language,
                                      vad_filter=True, word_timestamps=True, hotwords=hotwords)
    cues = []
    for segment in segments:
        text = " ".join(segment.text.split())
        if text:
            start = max(0, round(segment.start * 1000))
            cues.append({"start_ms": start, "end_ms": max(start + 1, round(segment.end * 1000)),
                         "text": text})
    if not cues:
        raise ValueError("No speech was recognized. Check the chosen audio track.")
    return cues, info.language


def transcribe(source, out, model, language, device, hotwords=None):
    suffix = out.suffix.lower()
    if suffix not in (".srt", ".txt"):
        raise ValueError("--out must end in .srt or .txt.")
    if not source.is_file():
        raise ValueError("--source must be an existing local media file.")
    with source.open("rb") as media:
        media_hash = hashlib.file_digest(media, "sha256").hexdigest()
    identity = {"source_sha256": media_hash, "engine": "faster-whisper", "model": model,
                "language": language}
    if hotwords:
        identity["hotwords"] = hotwords
    record = out.with_suffix(out.suffix + ".asr.json")
    if record.is_file():
        old = json.loads(record.read_text(encoding="utf-8"))
        if "timeline" not in old and old.get("input") == identity and suffix == ".srt":
            out = out.with_name(f"{out.stem}.{TIMELINE}{out.suffix}")
            record = out.with_suffix(out.suffix + ".asr.json")
    reused = record.is_file()
    if not reused:
        if out.exists():
            raise ValueError("Output already exists without an ASR record. Use it directly if its source is known, or choose a new output path.")
        cues, detected = recognize(source, model, language, device, hotwords)
        payload = {"input": identity, "timeline": TIMELINE, "detected_language": detected, "cues": cues}
        publish_new(record, json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    # The record commits first. A retry can restore the subtitle after an interrupted export.
    payload = json.loads(record.read_text(encoding="utf-8"))
    if payload["input"] != identity:
        raise ValueError("Existing ASR record belongs to different media, model, language or terminology. Choose a new output path.")
    if suffix == ".srt" and payload.get("timeline") != TIMELINE:
        raise ValueError("Existing record uses another subtitle timeline. Choose a new output path.")
    data = render(payload["cues"], suffix).encode("utf-8")
    if not out.exists():
        publish_new(out, data)
    if out.read_bytes() != data:
        raise ValueError("The transcript has been edited. Keep it as a separate source or choose a new output path.")
    return {"status": "reused" if reused else "transcribed", "out": str(out),
            "cues": len(payload["cues"]), "source_sha256": media_hash,
            "timeline": payload.get("timeline"), "network_used": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="User-provided or authorized local audio/video")
    parser.add_argument("--out", type=Path, required=True, help="Task-local .srt or .txt output")
    parser.add_argument("--model", default="large-v3", help="Local model directory or already cached model name")
    parser.add_argument("--language", default="zh", help="Whisper language code, or auto")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--hotwords", help="Optional course terms from a title or glossary")
    args = parser.parse_args(argv)
    try:
        result = transcribe(args.source, args.out, args.model, args.language, args.device, args.hotwords)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
