"""
services/audio_extractor.py
Extracts audio from a video file and saves it as a WAV file for Whisper.
"""

import os
import subprocess
import shutil
from pathlib import Path

import config

# ── Refresh PATH from Windows registry so winget-installed FFmpeg is found ───
# This fixes "FFmpeg not found" when the server started before FFmpeg install.
def _refresh_windows_path():
    """Merge Machine + User PATH from the Windows registry into os.environ."""
    try:
        import winreg
        paths = []
        for hive, sub in [
            (winreg.HKEY_LOCAL_MACHINE,
             r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, r"Environment"),
        ]:
            try:
                key = winreg.OpenKey(hive, sub)
                val, _ = winreg.QueryValueEx(key, "PATH")
                paths.append(val)
                winreg.CloseKey(key)
            except FileNotFoundError:
                pass
        if paths:
            os.environ["PATH"] = os.pathsep.join(paths)
    except Exception:
        pass  # Non-Windows or registry unavailable — skip silently

_refresh_windows_path()


def _ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def extract_audio(video_path: str, video_id: int) -> str:
    """
    Extract audio from a video file and save as WAV.
    Returns the path to the extracted audio file.
    Raises RuntimeError on failure.
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    audio_path = config.TEMP_AUDIO_FOLDER / f"audio_{video_id}.wav"

    # ── Try ffmpeg first (fastest, most reliable) ─────────────────────────────
    if _ffmpeg_available():
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-vn",                   # no video
                "-acodec", "pcm_s16le", # WAV PCM 16-bit
                "-ar", "16000",          # 16 kHz — Whisper's preferred rate
                "-ac", "1",              # mono
                str(audio_path),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"FFmpeg audio extraction failed:\n{result.stderr[-500:]}"
            )
        return str(audio_path)

    # ── Fallback: moviepy ─────────────────────────────────────────────────────
    try:
        from moviepy.editor import VideoFileClip
        with VideoFileClip(str(video_path)) as clip:
            if clip.audio is None:
                raise RuntimeError("Video has no audio track.")
            clip.audio.write_audiofile(
                str(audio_path),
                fps=16000,
                nbytes=2,
                codec="pcm_s16le",
                logger=None,
            )
        return str(audio_path)
    except ImportError:
        raise RuntimeError(
            "Neither FFmpeg nor moviepy is available. "
            "Please install FFmpeg: https://ffmpeg.org/download.html"
        )


def get_video_duration(video_path: str) -> float | None:
    """Return video duration in seconds using ffprobe, or None if unavailable."""
    if not shutil.which("ffprobe"):
        return None
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
        )
        return float(result.stdout.strip())
    except Exception:
        return None


def cleanup_audio(video_id: int):
    """Delete temp audio file after transcription is complete."""
    audio_path = config.TEMP_AUDIO_FOLDER / f"audio_{video_id}.wav"
    try:
        audio_path.unlink(missing_ok=True)
    except Exception:
        pass
