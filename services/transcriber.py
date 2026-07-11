"""
services/transcriber.py
Transcribes audio using OpenAI Whisper (runs locally, no API key needed).
Returns full text + timestamped segments stored in SQLite.
"""

import re
from pathlib import Path

import config

# Lazy-load Whisper to avoid slow startup time
_whisper_model = None


def _get_model():
    global _whisper_model
    if _whisper_model is None:
        import whisper
        print(f"[Whisper] Loading '{config.WHISPER_MODEL}' model…")
        _whisper_model = whisper.load_model(config.WHISPER_MODEL)
        print("[Whisper] Model loaded.")
    return _whisper_model


def transcribe(audio_path: str) -> dict:
    """
    Transcribe audio file using Whisper.
    Returns:
        {
          "text": str,                   # full transcript
          "language": str,               # detected language code
          "segments": [                  # list of segments with timestamps
              {
                "id": int,
                "start": float,          # seconds
                "end": float,
                "text": str,
                "timestamp_label": str,  # e.g. "0:04:32"
              },
              ...
          ]
        }
    """
    audio_path = Path(audio_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    model = _get_model()
    print(f"[Whisper] Transcribing {audio_path.name}…")

    result = model.transcribe(
        str(audio_path),
        verbose=False,
        word_timestamps=False,
    )

    segments = []
    for seg in result.get("segments", []):
        start_sec = seg["start"]
        segments.append({
            "id": seg["id"],
            "start": start_sec,
            "end": seg["end"],
            "text": seg["text"].strip(),
            "timestamp_label": _fmt_timestamp(start_sec),
        })

    print(f"[Whisper] Done. Language: {result.get('language', 'unknown')}, "
          f"{len(segments)} segments.")

    return {
        "text": result["text"].strip(),
        "language": result.get("language", "unknown"),
        "segments": segments,
    }


def search_transcript(segments: list, query: str) -> list:
    """
    Simple keyword search over transcript segments.
    Returns matching segments sorted by relevance (match count desc).
    """
    query_lower = query.lower()
    keywords = [w for w in re.split(r'\W+', query_lower) if len(w) > 2]

    scored = []
    for seg in segments:
        text_lower = seg["text"].lower()
        score = sum(text_lower.count(kw) for kw in keywords)
        if score > 0:
            scored.append((score, seg))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [seg for _, seg in scored[:10]]


def find_timestamp_for_topic(segments: list, topic: str) -> str | None:
    """
    Find the earliest segment timestamp that mentions a topic.
    Returns a formatted timestamp string like '0:04:32' or None.
    """
    matches = search_transcript(segments, topic)
    if matches:
        return matches[0].get("timestamp_label")
    return None


def _fmt_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS or M:SS string."""
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"
