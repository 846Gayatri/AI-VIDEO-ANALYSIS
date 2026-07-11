"""
config.py — Central configuration for AI Video Analysis System
Loads settings from environment variables / .env file
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

# ── Base directories ──────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
FRAMES_FOLDER = BASE_DIR / "frames"
DATABASE_PATH = BASE_DIR / "database" / "analysis.db"
TEMP_AUDIO_FOLDER = BASE_DIR / "temp_audio"

# Create all required directories on import
for folder in [UPLOAD_FOLDER, FRAMES_FOLDER, TEMP_AUDIO_FOLDER,
               DATABASE_PATH.parent]:
    folder.mkdir(parents=True, exist_ok=True)

# ── Flask ─────────────────────────────────────────────────────────────────────
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-insecure-key-change-in-production")
MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500 MB max upload size
ALLOWED_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm", "m4v"}

# ── Whisper ───────────────────────────────────────────────────────────────────
# Options: tiny, base, small, medium, large
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

# ── Google Gemini ─────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-1.5-flash")
GEMINI_VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-1.5-flash")

# ── Frame extraction ──────────────────────────────────────────────────────────
FRAME_INTERVAL_SECONDS = 5   # Extract 1 frame every N seconds
MAX_FRAMES_FOR_VISUAL_QA = 8  # Send at most N frames to vision model per query

# ── Processing pipeline status labels ────────────────────────────────────────
STATUS_QUEUED = "queued"
STATUS_EXTRACTING_AUDIO = "extracting_audio"
STATUS_TRANSCRIBING = "transcribing"
STATUS_SUMMARIZING = "summarizing"
STATUS_EXTRACTING_FRAMES = "extracting_frames"
STATUS_READY = "ready"
STATUS_ERROR = "error"

PIPELINE_STEPS = [
    STATUS_EXTRACTING_AUDIO,
    STATUS_TRANSCRIBING,
    STATUS_SUMMARIZING,
    STATUS_EXTRACTING_FRAMES,
    STATUS_READY,
]

STEP_PROGRESS = {
    STATUS_QUEUED: 0,
    STATUS_EXTRACTING_AUDIO: 15,
    STATUS_TRANSCRIBING: 35,
    STATUS_SUMMARIZING: 65,
    STATUS_EXTRACTING_FRAMES: 85,
    STATUS_READY: 100,
    STATUS_ERROR: -1,
}

STEP_LABELS = {
    STATUS_QUEUED: "Queued…",
    STATUS_EXTRACTING_AUDIO: "Extracting audio…",
    STATUS_TRANSCRIBING: "Transcribing with Whisper…",
    STATUS_SUMMARIZING: "Generating AI summary…",
    STATUS_EXTRACTING_FRAMES: "Extracting video frames…",
    STATUS_READY: "Analysis complete!",
    STATUS_ERROR: "Processing failed",
}
