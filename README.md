# 🎬 AI Video Analysis System

> An agentic AI system that automatically analyzes videos — extracts audio, transcribes speech, generates structured summaries, and answers questions using intelligent routing.

![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python)
![Flask](https://img.shields.io/badge/Flask-3.0-black?style=flat-square&logo=flask)
![Whisper](https://img.shields.io/badge/OpenAI-Whisper-412991?style=flat-square&logo=openai)
![Gemini](https://img.shields.io/badge/Google-Gemini_3-4285F4?style=flat-square&logo=google)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=flat-square&logo=sqlite)

---

## ✨ Features

- 📤 **Drag-and-drop video upload** — MP4, MOV, AVI, MKV, WebM supported
- 🎙️ **Automatic transcription** — OpenAI Whisper with full timestamp support
- 🤖 **AI Summarization** — Google Gemini generates structured JSON summaries
- 🧠 **Agentic Q&A Routing** — Routes questions to the right tool automatically:
  - 📋 **Summary** → "What is this video about?"
  - 💬 **Content** → "What did he say about X?" (searches transcript)
  - 👁️ **Visual** → "What color is the background?" (analyzes frames with Vision AI)
  - ⏱️ **Timestamp** → "When was X mentioned?" (searches Whisper segments)
- 🖼️ **Frame extraction** — OpenCV extracts 1 frame/5s for visual analysis
- 💾 **Persistent history** — SQLite stores transcripts, summaries & chat history
- 🎨 **Premium dark UI** — Glassmorphism, animations, responsive design

---

## 🏗️ Architecture

```
AI VIDEO ANALYSIS/
├── app.py                  # Flask app — routes + background pipeline
├── config.py               # Central config, paths, constants
├── requirements.txt        # All Python dependencies
├── .env.template           # Environment variables template
├── start.ps1               # Windows startup script (handles PATH)
│
├── database/
│   └── db.py               # SQLite schema + CRUD helpers
│
├── services/
│   ├── audio_extractor.py  # FFmpeg audio extraction
│   ├── transcriber.py      # Whisper transcription + timestamp search
│   ├── summarizer.py       # Gemini summarization + content Q&A
│   ├── qa_router.py        # Agentic question classifier + router
│   └── frame_analyzer.py   # OpenCV frames + Gemini Vision Q&A
│
├── static/
│   ├── css/style.css       # Premium dark-mode UI
│   └── js/main.js          # Upload, chat, progress polling, seek
│
└── templates/
    ├── index.html          # Landing page + drag-and-drop upload
    └── analysis.html       # Video player + summary + Q&A chat
```

### Pipeline Flow

```
Upload Video
    │
    ▼
Extract Audio (FFmpeg) ──► WAV 16kHz mono
    │
    ▼
Transcribe (Whisper) ──► Full text + timestamped segments
    │
    ▼
Summarize (Gemini) ──► summary + key_topics + key_entities
    │
    ▼
Extract Frames (OpenCV) ──► 1 frame every 5 seconds
    │
    ▼
Ready ✓  ──► Q&A Chat (Agentic Router)
```

---

## 🚀 Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/846Gayatri/AI-VIDEO-ANALYSIS.git
cd AI-VIDEO-ANALYSIS
```

### 2. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 3. Install FFmpeg (required for audio extraction)

**Windows** (via winget):
```powershell
winget install --id Gyan.FFmpeg
```

**Mac**:
```bash
brew install ffmpeg
```

**Linux**:
```bash
sudo apt install ffmpeg
```

### 4. Set up your API key

Copy `.env.template` to `.env` and add your Gemini API key:
```bash
cp .env.template .env
```

Edit `.env`:
```
GEMINI_API_KEY=your_gemini_api_key_here
FLASK_SECRET_KEY=any_random_secret_string
```

Get a free Gemini API key at: https://aistudio.google.com/app/apikey

### 5. Run the app

**Windows:**
```powershell
.\start.ps1
```

**Mac/Linux:**
```bash
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

---

## 🔧 Tech Stack

| Component | Technology |
|---|---|
| Backend | Python 3.12 + Flask |
| Transcription | OpenAI Whisper (`base` model, runs locally) |
| AI Summarization | Google Gemini 3 Flash |
| Visual Analysis | Google Gemini 3 Flash (Vision) |
| Frame Extraction | OpenCV (`opencv-python`) |
| Audio Extraction | FFmpeg + MoviePy |
| Database | SQLite |
| Frontend | HTML5 + Vanilla CSS + JavaScript |

---

## 📝 Environment Variables

| Variable | Description | Required |
|---|---|---|
| `GEMINI_API_KEY` | Google AI Studio API key | ✅ Yes |
| `FLASK_SECRET_KEY` | Flask session secret | ✅ Yes |
| `WHISPER_MODEL` | Whisper model size (`tiny`/`base`/`small`) | Optional (default: `base`) |
| `GEMINI_TEXT_MODEL` | Gemini model for text | Optional |
| `GEMINI_VISION_MODEL` | Gemini model for vision | Optional |

---

## ⚠️ Notes

- The **first video upload** will take longer — Whisper downloads the `base` model (~150MB) automatically
- `.env` file is excluded from git — never commit your API keys
- Uploaded videos and extracted frames are excluded from git (local storage only)

---

## 📄 License

MIT License — free to use, modify, and distribute.
