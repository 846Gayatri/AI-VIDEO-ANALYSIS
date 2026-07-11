"""
app.py — Flask entry point for AI Video Analysis System
Handles all routes and runs the processing pipeline in background threads.
"""

import os
import uuid
import threading
from pathlib import Path

from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, send_from_directory)
from werkzeug.utils import secure_filename

import config
from database import db
from services import (audio_extractor, transcriber,
                      summarizer, frame_analyzer, qa_router)
from services.qa_router import QUESTION_TYPE_LABELS

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

# Initialise database on startup
db.init_db()


# ── Helpers ───────────────────────────────────────────────────────────────────

def allowed_file(filename: str) -> bool:
    return ("." in filename and
            filename.rsplit(".", 1)[1].lower() in config.ALLOWED_EXTENSIONS)


def _unique_filename(original: str) -> str:
    """Prepend a UUID to avoid collisions."""
    ext = Path(original).suffix
    return f"{uuid.uuid4().hex}{ext}"


# ── Processing Pipeline ───────────────────────────────────────────────────────

def run_pipeline(video_id: int, video_path: str, filename: str):
    """
    Full processing pipeline — runs in a background thread.
    Steps: extract audio → transcribe → summarize → extract frames
    """
    try:
        # 1. Extract audio
        db.update_video_status(video_id, config.STATUS_EXTRACTING_AUDIO)
        duration = audio_extractor.get_video_duration(video_path)
        if duration:
            db.update_video_status(video_id, config.STATUS_EXTRACTING_AUDIO,
                                   duration=duration)
        audio_path = audio_extractor.extract_audio(video_path, video_id)

        # 2. Transcribe with Whisper
        db.update_video_status(video_id, config.STATUS_TRANSCRIBING)
        result = transcriber.transcribe(audio_path)
        db.save_transcript(
            video_id=video_id,
            full_text=result["text"],
            segments=result["segments"],
            language=result["language"],
        )
        audio_extractor.cleanup_audio(video_id)

        # 3. Summarize with Gemini
        db.update_video_status(video_id, config.STATUS_SUMMARIZING)
        summary_data = summarizer.summarize(result["text"], filename)
        db.save_summary(
            video_id=video_id,
            summary_text=summary_data["summary"],
            key_topics=summary_data["key_topics"],
            key_entities=summary_data["key_entities"],
        )

        # 4. Extract frames
        db.update_video_status(video_id, config.STATUS_EXTRACTING_FRAMES)
        frame_analyzer.extract_frames(video_path, video_id)

        # Done!
        db.update_video_status(video_id, config.STATUS_READY)
        print(f"[Pipeline] Video {video_id} processing complete.")

    except Exception as exc:
        error_msg = str(exc)
        print(f"[Pipeline] ERROR for video {video_id}: {error_msg}")
        db.update_video_status(video_id, config.STATUS_ERROR,
                               error_msg=error_msg)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Landing page — shows upload UI and recent videos."""
    videos = db.get_all_videos()
    return render_template("index.html", videos=videos)


@app.route("/upload", methods=["POST"])
def upload_video():
    """Receive uploaded video, save to disk, start pipeline in background."""
    if "video" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["video"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "error": f"Unsupported format. Allowed: {', '.join(config.ALLOWED_EXTENSIONS).upper()}"
        }), 400

    original_name = secure_filename(file.filename)
    save_name = _unique_filename(original_name)
    save_path = config.UPLOAD_FOLDER / save_name

    file.save(str(save_path))
    file_size = save_path.stat().st_size

    # Create DB record
    video_id = db.create_video(
        filename=original_name,
        filepath=str(save_path),
        file_size=file_size,
    )

    # Start background pipeline
    thread = threading.Thread(
        target=run_pipeline,
        args=(video_id, str(save_path), original_name),
        daemon=True,
    )
    thread.start()

    return jsonify({
        "video_id": video_id,
        "filename": original_name,
        "status": config.STATUS_QUEUED,
    })


@app.route("/status/<int:video_id>")
def get_status(video_id: int):
    """Poll endpoint — returns current processing status and progress %."""
    video = db.get_video(video_id)
    if not video:
        return jsonify({"error": "Video not found"}), 404

    status = video["status"]
    return jsonify({
        "video_id": video_id,
        "status": status,
        "progress": config.STEP_PROGRESS.get(status, 0),
        "label": config.STEP_LABELS.get(status, "Processing…"),
        "error": video.get("error_msg"),
    })


@app.route("/analysis/<int:video_id>")
def analysis(video_id: int):
    """Analysis page — video player, summary, and Q&A chat."""
    video = db.get_video(video_id)
    if not video:
        return redirect(url_for("index"))

    summary = db.get_summary(video_id)
    chat = db.get_chat_history(video_id)
    all_videos = db.get_all_videos()

    # Make video path relative for serving
    video_filename = Path(video["filepath"]).name

    return render_template(
        "analysis.html",
        video=video,
        video_filename=video_filename,
        summary=summary,
        chat_history=chat,
        all_videos=all_videos,
        question_type_labels=QUESTION_TYPE_LABELS,
        status_labels=config.STEP_LABELS,
        step_progress=config.STEP_PROGRESS,
        status_ready=config.STATUS_READY,
        status_error=config.STATUS_ERROR,
    )


@app.route("/ask/<int:video_id>", methods=["POST"])
def ask_question(video_id: int):
    """Receive a question, route it through the agentic system, return answer."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Question cannot be empty"}), 400

    video = db.get_video(video_id)
    if not video:
        return jsonify({"error": "Video not found"}), 404

    if video["status"] != config.STATUS_READY:
        return jsonify({
            "error": "Video is still being processed. Please wait."
        }), 409

    result = qa_router.route_question(video_id, question)

    # Persist to chat history
    db.save_chat(
        video_id=video_id,
        question=question,
        answer=result["answer"],
        question_type=result["question_type"],
        answer_timestamp=result.get("timestamp"),
    )

    return jsonify({
        "answer": result["answer"],
        "question_type": result["question_type"],
        "timestamp": result.get("timestamp"),
        "type_meta": QUESTION_TYPE_LABELS.get(result["question_type"], {}),
    })


@app.route("/api/chat/<int:video_id>")
def get_chat(video_id: int):
    """Return full chat history for a video as JSON."""
    chat = db.get_chat_history(video_id)
    return jsonify({"chat": chat})


@app.route("/api/videos")
def get_videos():
    """Return all videos as JSON for sidebar updates."""
    videos = db.get_all_videos()
    return jsonify({"videos": videos})


@app.route("/history")
def history():
    """Redirect to index — history is shown in the sidebar."""
    return redirect(url_for("index"))


@app.route("/delete/<int:video_id>", methods=["DELETE"])
def delete_video(video_id: int):
    """Delete a video and all its associated data."""
    video = db.get_video(video_id)
    if not video:
        return jsonify({"error": "Video not found"}), 404

    # Clean up files
    try:
        Path(video["filepath"]).unlink(missing_ok=True)
    except Exception:
        pass

    frames_dir = config.FRAMES_FOLDER / str(video_id)
    if frames_dir.exists():
        import shutil
        shutil.rmtree(frames_dir, ignore_errors=True)

    # Delete DB records (cascade handles transcripts, summaries, chat)
    with db.get_connection() as conn:
        conn.execute("DELETE FROM videos WHERE id=?", (video_id,))

    return jsonify({"success": True})


@app.route("/regenerate/<int:video_id>", methods=["POST"])
def regenerate_summary(video_id: int):
    """Re-run summarization for a video whose summary failed."""
    video = db.get_video(video_id)
    if not video:
        return jsonify({"error": "Video not found"}), 404

    transcript = db.get_transcript(video_id)
    if not transcript:
        return jsonify({"error": "No transcript found. Cannot generate summary."}), 400

    try:
        summary_data = summarizer.summarize(
            transcript["full_text"], video["filename"]
        )
        db.save_summary(
            video_id=video_id,
            summary_text=summary_data["summary"],
            key_topics=summary_data["key_topics"],
            key_entities=summary_data["key_entities"],
        )
        return jsonify({
            "success": True,
            "summary": summary_data["summary"],
            "key_topics": summary_data["key_topics"],
            "key_entities": summary_data["key_entities"],
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Static file serving ───────────────────────────────────────────────────────

@app.route("/uploads/<path:filename>")
def serve_upload(filename):
    return send_from_directory(config.UPLOAD_FOLDER, filename)


@app.route("/frames/<int:video_id>/<path:filename>")
def serve_frame(video_id, filename):
    frame_dir = config.FRAMES_FOLDER / str(video_id)
    return send_from_directory(frame_dir, filename)


# ── Error handlers ────────────────────────────────────────────────────────────

@app.errorhandler(413)
def file_too_large(e):
    return jsonify({"error": "File too large. Maximum size is 500MB."}), 413


@app.errorhandler(404)
def not_found(e):
    return redirect(url_for("index"))


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  AI Video Analysis System")
    print("  http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
