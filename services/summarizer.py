"""
services/summarizer.py
Generates structured summaries from transcripts using Google Gemini.
"""

import json
import re

from google import genai
from google.genai import types

import config

# Create client once on import
_client = None

def _get_client():
    global _client
    if _client is None and config.GEMINI_API_KEY:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def _get_model_name(vision: bool = False) -> str:
    return config.GEMINI_VISION_MODEL if vision else config.GEMINI_TEXT_MODEL


def summarize(transcript_text: str, video_filename: str = "") -> dict:
    """
    Generate a structured summary of a video transcript.
    Returns:
        {
          "summary": str,       # 3-5 paragraph executive summary
          "key_topics": list,   # list of key topics/themes
          "key_entities": list, # people, places, orgs mentioned
        }
    """
    if not config.GEMINI_API_KEY:
        return _fallback_summary(transcript_text)

    prompt = f"""You are an expert video analyst. Analyze this video transcript and provide a structured summary.

VIDEO: {video_filename or 'Unknown'}

TRANSCRIPT:
{transcript_text[:15000]}  

{"[transcript truncated for length]" if len(transcript_text) > 15000 else ""}

Respond ONLY with valid JSON in this exact format:
{{
  "summary": "A clear 3-5 paragraph summary of the video content, covering the main topics, key points, and overall message.",
  "key_topics": ["topic1", "topic2", "topic3", "topic4", "topic5"],
  "key_entities": ["person/place/org 1", "person/place/org 2"]
}}

Make the summary informative and specific to the actual content. Do not be generic."""

    client = _get_client()
    response = client.models.generate_content(
        model=_get_model_name(),
        contents=prompt,
    )
    raw = response.text.strip()

    # Strip markdown code fences if present
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        data = json.loads(raw)
        return {
            "summary": data.get("summary", ""),
            "key_topics": data.get("key_topics", []),
            "key_entities": data.get("key_entities", []),
        }
    except json.JSONDecodeError:
        # Fallback: treat whole response as summary text
        return {
            "summary": raw,
            "key_topics": [],
            "key_entities": [],
        }


def answer_content_question(transcript_text: str, segments: list,
                             question: str) -> dict:
    """
    Answer a content-based question using the full transcript.
    Returns: { "answer": str, "timestamp": str|None }
    """
    if not config.GEMINI_API_KEY:
        return {"answer": "API key not configured.", "timestamp": None}

    prompt = f"""You are a helpful video analysis assistant. Answer the user's question based ONLY on the video transcript below.
If the answer is not found in the transcript, say so honestly.
If you can identify WHEN in the video this was discussed, include the timestamp in your answer.

TRANSCRIPT (with timestamps):
{_format_segments_for_prompt(segments, max_chars=12000)}

QUESTION: {question}

Give a clear, direct answer. If relevant, mention the timestamp like: "This was mentioned at [2:34]"."""

    client = _get_client()
    response = client.models.generate_content(
        model=_get_model_name(),
        contents=prompt,
    )
    answer_text = response.text.strip()

    # Extract timestamp if mentioned
    ts_match = re.search(r'\[(\d+:\d{2}(?::\d{2})?)\]', answer_text)
    timestamp = ts_match.group(1) if ts_match else None

    return {"answer": answer_text, "timestamp": timestamp}


def answer_summary_question(summary_text: str, question: str) -> dict:
    """
    Answer a high-level question about the video using its stored summary.
    """
    if not config.GEMINI_API_KEY:
        return {"answer": summary_text, "timestamp": None}

    prompt = f"""Based on this video summary, answer the user's question.

SUMMARY:
{summary_text}

QUESTION: {question}

Give a clear, concise answer."""

    client = _get_client()
    response = client.models.generate_content(
        model=_get_model_name(),
        contents=prompt,
    )
    return {"answer": response.text.strip(), "timestamp": None}


def _format_segments_for_prompt(segments: list, max_chars: int = 12000) -> str:
    """Format segments as timestamped text for LLM prompts."""
    lines = []
    total = 0
    for seg in segments:
        line = f"[{seg['timestamp_label']}] {seg['text']}"
        total += len(line)
        if total > max_chars:
            lines.append("… (transcript continues)")
            break
        lines.append(line)
    return "\n".join(lines)


def _fallback_summary(text: str) -> dict:
    """Return a basic summary when no API key is set."""
    words = text.split()
    snippet = " ".join(words[:200]) + ("…" if len(words) > 200 else "")
    return {
        "summary": f"(No API key configured — showing transcript excerpt)\n\n{snippet}",
        "key_topics": [],
        "key_entities": [],
    }
