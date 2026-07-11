"""
services/qa_router.py
Agentic question router — the core differentiator.
Classifies each user question into a type and routes it to the correct tool.

Question types:
  - "summary"    → return stored summary
  - "content"    → search transcript + LLM answer
  - "visual"     → OpenCV frames + Gemini Vision
  - "timestamp"  → find when something was mentioned
"""

import re
import json

from google import genai

import config
from database import db
from services import transcriber, summarizer, frame_analyzer

_client = None

def _get_client():
    global _client
    if _client is None and config.GEMINI_API_KEY:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client

# ── Question type keyword rules (fast, no API call needed) ────────────────────
_SUMMARY_KEYWORDS = [
    "what is this video about", "summarize", "summary", "overview",
    "what does this video cover", "what is the video about",
    "give me a summary", "brief overview", "main topic", "main theme",
    "what is discussed", "overall", "tldr", "tl;dr",
]

_VISUAL_KEYWORDS = [
    "color", "colour", "look like", "appear", "show", "display",
    "how many people", "who is in", "what is on screen", "what is shown",
    "background", "wearing", "dress", "shirt", "room", "place", "location",
    "text on screen", "logo", "graphic", "image", "picture", "visible",
    "scene", "environment", "setting", "object", "car", "vehicle",
]

_TIMESTAMP_KEYWORDS = [
    "when", "at what time", "what time", "timestamp", "minute",
    "which part", "where in the video", "at what point",
]


def classify_question(question: str) -> str:
    """
    Classify a question using keyword rules first (fast path),
    then fall back to LLM classification if ambiguous.
    Returns: 'summary' | 'visual' | 'timestamp' | 'content'
    """
    q_lower = question.lower().strip()

    # Fast rule-based classification
    if any(kw in q_lower for kw in _SUMMARY_KEYWORDS):
        return "summary"

    if any(kw in q_lower for kw in _VISUAL_KEYWORDS):
        return "visual"

    if any(kw in q_lower for kw in _TIMESTAMP_KEYWORDS):
        return "timestamp"

    # LLM-based classification for ambiguous questions
    if config.GEMINI_API_KEY:
        return _llm_classify(question)

    return "content"  # safe default


def _llm_classify(question: str) -> str:
    """Use LLM to classify ambiguous question types."""
    prompt = f"""Classify this video analysis question into exactly ONE category.

Categories:
- "summary"   → asks about the overall topic, main points, or general content of the video
- "visual"    → asks about things that can only be seen (colors, objects, people, text on screen, locations)
- "timestamp" → asks WHEN something happened or was mentioned in the video
- "content"   → asks about specific information said or discussed in the video

Question: "{question}"

Respond with ONLY the category word, nothing else. Choose from: summary, visual, timestamp, content"""

    try:
        client = _get_client()
        response = client.models.generate_content(
            model=config.GEMINI_TEXT_MODEL,
            contents=prompt,
        )
        result = response.text.strip().lower()
        if result in ("summary", "visual", "timestamp", "content"):
            return result
    except Exception:
        pass

    return "content"


def route_question(video_id: int, question: str) -> dict:
    """
    Main entry point — classify the question and route to the right tool.
    Returns:
        {
          "answer": str,
          "question_type": str,
          "timestamp": str | None,
        }
    """
    question_type = classify_question(question)
    print(f"[Router] Question type: '{question_type}' for: '{question[:80]}'")

    # ── Get needed data from DB ───────────────────────────────────────────────
    transcript_data = db.get_transcript(video_id)
    summary_data = db.get_summary(video_id)

    # ── Route to the correct tool ─────────────────────────────────────────────
    if question_type == "summary":
        if summary_data:
            result = summarizer.answer_summary_question(
                summary_data["summary_text"], question
            )
        elif transcript_data:
            result = summarizer.answer_content_question(
                transcript_data["full_text"],
                transcript_data["segments"],
                question,
            )
        else:
            result = {"answer": "No analysis data available for this video yet.", "timestamp": None}

    elif question_type == "visual":
        result = frame_analyzer.answer_visual_question(video_id, question)

    elif question_type == "timestamp":
        if transcript_data:
            ts = transcriber.find_timestamp_for_topic(
                transcript_data["segments"], question
            )
            if ts:
                result = summarizer.answer_content_question(
                    transcript_data["full_text"],
                    transcript_data["segments"],
                    question,
                )
                if not result.get("timestamp"):
                    result["timestamp"] = ts
            else:
                result = {
                    "answer": f"I couldn't find a specific mention of that topic in the transcript.",
                    "timestamp": None,
                }
        else:
            result = {"answer": "Transcript not available.", "timestamp": None}

    else:  # content (default)
        if transcript_data:
            result = summarizer.answer_content_question(
                transcript_data["full_text"],
                transcript_data["segments"],
                question,
            )
        else:
            result = {"answer": "Transcript not available for this video.", "timestamp": None}

    result["question_type"] = question_type
    return result


# ── Question type display metadata ────────────────────────────────────────────
QUESTION_TYPE_LABELS = {
    "summary": {"label": "Summary", "icon": "📋", "color": "#6366f1"},
    "content": {"label": "Content", "icon": "💬", "color": "#06b6d4"},
    "visual":  {"label": "Visual",  "icon": "👁️", "color": "#a855f7"},
    "timestamp": {"label": "Timestamp", "icon": "⏱️", "color": "#f59e0b"},
}
