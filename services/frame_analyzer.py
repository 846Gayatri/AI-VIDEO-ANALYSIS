"""
services/frame_analyzer.py
Extracts video frames using OpenCV and answers visual questions
using Google Gemini Vision.
"""

import base64
import re
from pathlib import Path

import cv2

import config
from database import db

from google import genai
from google.genai import types

_client = None

def _get_client():
    global _client
    if _client is None and config.GEMINI_API_KEY:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def extract_frames(video_path: str, video_id: int,
                   interval_sec: int = None) -> list[dict]:
    """
    Extract one frame every `interval_sec` seconds from the video.
    Saves frames as JPEG in frames/<video_id>/ directory.
    Saves each frame's path + timestamp to DB.
    Returns list of { frame_path, timestamp_sec }.
    """
    interval_sec = interval_sec or config.FRAME_INTERVAL_SECONDS
    output_dir = config.FRAMES_FOLDER / str(video_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_interval = max(1, int(fps * interval_sec))

    extracted = []
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_interval == 0:
            timestamp_sec = frame_idx / fps
            frame_filename = f"frame_{frame_idx:06d}.jpg"
            frame_path = output_dir / frame_filename

            cv2.imwrite(str(frame_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])

            db.save_frame_caption(
                video_id=video_id,
                frame_path=str(frame_path),
                timestamp_sec=timestamp_sec,
                caption=None,
            )
            extracted.append({
                "frame_path": str(frame_path),
                "timestamp_sec": timestamp_sec,
            })

        frame_idx += 1

    cap.release()
    print(f"[Frames] Extracted {len(extracted)} frames from video {video_id}.")
    return extracted


def answer_visual_question(video_id: int, question: str) -> dict:
    """
    Answer a visual question by sending sampled frames to Gemini Vision.
    Returns: { "answer": str, "timestamp": str|None }
    """
    frames = db.get_frame_captions(video_id)

    if not frames:
        return {
            "answer": "No frames were extracted from this video to answer visual questions.",
            "timestamp": None,
        }

    if not config.GEMINI_API_KEY:
        return {
            "answer": "Visual analysis requires a Gemini API key. Please configure one in your .env file.",
            "timestamp": None,
        }

    # Sample at most MAX_FRAMES_FOR_VISUAL_QA evenly spaced frames
    max_frames = config.MAX_FRAMES_FOR_VISUAL_QA
    step = max(1, len(frames) // max_frames)
    sampled = frames[::step][:max_frames]

    # Build content list for new SDK: interleave text + images
    client = _get_client()
    content_parts = []

    # System prompt text
    content_parts.append(
        types.Part.from_text(
            f"""You are analyzing a video to answer a visual question.
You have been given {len(sampled)} frames sampled from throughout the video.
Each frame is labeled with its timestamp in the video.

QUESTION: {question}

Carefully examine all frames and give a specific, accurate answer.
If relevant, mention which frame (timestamp) you found the answer in.
If you cannot determine the answer from the frames, say so clearly."""
        )
    )

    for frame_info in sampled:
        frame_path = Path(frame_info["frame_path"])
        ts = _fmt_timestamp(frame_info["timestamp_sec"])

        if not frame_path.exists():
            continue

        with open(frame_path, "rb") as f:
            image_bytes = f.read()

        content_parts.append(types.Part.from_text(f"\n--- Frame at {ts} ---"))
        content_parts.append(
            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
        )

    response = client.models.generate_content(
        model=config.GEMINI_VISION_MODEL,
        contents=content_parts,
    )
    answer_text = response.text.strip()

    # Extract timestamp if mentioned
    ts_match = re.search(r'(\d+:\d{2}(?::\d{2})?)', answer_text)
    timestamp = ts_match.group(1) if ts_match else None

    return {"answer": answer_text, "timestamp": timestamp}


def _fmt_timestamp(seconds: float) -> str:
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"
