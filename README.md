# 🎙 VoiceShield AI — Deepfake Audio Detector

A full-stack web application that detects whether an audio clip is a **real human voice** or an **AI-generated / deepfake voice**.

---

## 🗂️ Project Structure

```
deepfake-detector/
├── client/              React + Vite + Tailwind CSS frontend
│   ├── src/
│   │   ├── App.jsx      Main application
│   │   ├── index.css    Global dark theme styles
│   │   └── main.jsx     React entry point
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── tailwind.config.js
│
├── server/              FastAPI Python backend
│   ├── main.py          API endpoints
│   ├── database.py      SQLite storage layer
│   └── requirements.txt
│
├── model/               Audio processing & ML logic
│   ├── detector.py      Feature extraction + rule-based scoring
│   └── visualizer.py    Waveform & spectrogram generator
│
├── uploads/             Temporary audio file storage
├── static/              Generated images (waveforms, spectrograms)
├── data.db              SQLite database (auto-created)
├── run.py               Backend launcher
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

| Tool    | Version |
|---------|---------|
| Python  | 3.10+   |
| Node.js | 18+     |
| pip     | latest  |

---

### Step 1 — Install Backend Dependencies

```bash
cd deepfake-detector

# Create a virtual environment (recommended)
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

# Install packages
pip install -r server/requirements.txt
```

> ⚠️ **librosa** requires `ffmpeg` for MP3 support.  
> Install via: `winget install FFmpeg` (Windows) or `brew install ffmpeg` (Mac)

---

### Step 2 — Run the Backend

```bash
# From the deepfake-detector/ directory
python run.py
```

Backend will start at: **http://localhost:8000**

API docs (Swagger UI): **http://localhost:8000/docs**

---

### Step 3 — Install Frontend Dependencies

Open a **second terminal**:

```bash
cd deepfake-detector/client
npm install
```

---

### Step 4 — Run the Frontend

```bash
npm run dev
```

Frontend will start at: **http://localhost:5173**

---

## 🔌 API Endpoints

| Method | Endpoint            | Description                    |
|--------|---------------------|-------------------------------- |
| GET    | `/health`           | Server liveness check          |
| POST   | `/upload`           | Upload audio file               |
| POST   | `/predict/{file_id}` | Run deepfake detection         |
| GET    | `/history`          | Get recent analyses             |
| DELETE | `/uploads/{file_id}` | Delete uploaded file           |

### Sample predict response

```json
{
  "result": "Fake",
  "confidence": 87.3,
  "risk": "High",
  "fake_score": 0.8730,
  "details": {
    "pitch_mean": 142.5,
    "pitch_std": 3.2,
    "mfcc_mean": -6.4,
    "spectral_centroid": 2140.0,
    "spectral_flatness": 0.0018,
    "zcr_mean": 0.041,
    "harmonic_ratio": 9.4,
    "voiced_ratio": 0.95
  },
  "waveform_path": "/static/waveform_abc123.png",
  "spectrogram_path": "/static/spectrogram_abc123.png"
}
```

---

## 🤖 Detection Logic

The engine extracts **10+ acoustic features** using [Librosa](https://librosa.org):

| Feature | Why it matters |
|---------|----------------|
| **Pitch (F0) std dev** | AI voices have unnaturally stable pitch |
| **MFCC consistency** | TTS systems produce overly smooth MFCCs |
| **Spectral flatness** | AI voices are more tonal, less noise-like |
| **Zero Crossing Rate** | Synthetic speech has uniform ZCR patterns |
| **Harmonic ratio** | AI voices often over-emphasize harmonics |
| **Voiced ratio** | TTS systems produce near-perfect voicing |
| **Spectral centroid** | Artificial brightness is common in TTS |

Each feature generates a rule score (0–1) and weighted average gives the final **fake score**.

---

## 🎨 Frontend Features

- 🌑 Dark glassmorphism UI
- 📂 Drag & drop + file picker
- 🎤 Live voice recording
- 📊 Waveform & Mel spectrogram viewer
- 🎯 Animated confidence meter
- 📋 Per-rule score breakdown
- 🔊 In-browser audio playback

---

## 🧪 Testing with a Sample Audio

You can test with any `.wav` or `.mp3` file. Some sources:
- Record your own voice using the built-in recorder
- Download samples from https://freesound.org
- Use AI-generated voice from ElevenLabs, Google TTS, etc. to test fake detection

---

## 📦 Stack Summary

| Layer     | Technology |
|-----------|-----------|
| Frontend  | React 18 + Vite + Tailwind CSS |
| Backend   | FastAPI + Uvicorn |
| Audio ML  | Librosa + NumPy + SciPy |
| Visuals   | Matplotlib |
| Database  | SQLite |

---

## 🛡️ Limitations

- This is a **rule-based heuristic** system, not a trained neural network. Accuracy depends on audio quality.
- Works best on speech recordings > 2 seconds.
- Advanced AI voices from models like ElevenLabs V2 may partially evade detection.
- For production use, replace rule scoring with a trained binary classifier (Random Forest / SVM on extracted features).

---

Made with ❤️ using Python, FastAPI, React, and Librosa.

