"""
main.py — FastAPI Backend Server
----------------------------------
Endpoints:
  GET  /health          → Server health check
  POST /upload          → Upload audio file
  POST /predict/{id}    → Run deepfake detection on uploaded file
  GET  /history         → Get recent analyses
  GET  /static/{...}    → Serve generated images
"""

import os
import sys
import uuid
import shutil
import logging
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

# ── Path setup so we can import the model package ──────────────────────────
ROOT_DIR   = Path(__file__).resolve().parent.parent
MODEL_DIR  = ROOT_DIR / "model"
UPLOAD_DIR = ROOT_DIR / "uploads"
STATIC_DIR = ROOT_DIR / "static"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(MODEL_DIR))

from model.detector    import detect
from model.visualizer  import generate_visuals
from server.database   import init_db, save_analysis, get_recent_analyses

# ── Startup ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("deepfake-detector")

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
init_db()

# ── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Deepfake Audio Detector API",
    description="Detect real vs AI-generated voices using signal analysis.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # In production, restrict this to your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated graphs
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Allowed file extensions
ALLOWED_EXT  = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}
MAX_FILE_MB  = 20
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health():
    """Quick liveness check."""
    return {"status": "ok", "service": "deepfake-audio-detector"}


@app.post("/upload", tags=["Detection"])
async def upload_audio(file: UploadFile = File(...)):
    """
    Upload an audio file (.wav / .mp3 / .ogg / .flac).
    Returns a file_id to be used with /predict.
    """
    # Validate extension
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXT)}",
        )

    # Read and validate size
    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {MAX_FILE_MB} MB.",
        )

    # Save to disk with unique ID
    file_id   = uuid.uuid4().hex
    save_path = UPLOAD_DIR / f"{file_id}{ext}"
    with open(save_path, "wb") as f:
        f.write(content)

    logger.info(f"Uploaded file → {save_path}")

    return {
        "file_id":  file_id,
        "filename": file.filename,
        "size_kb":  round(len(content) / 1024, 1),
        "ext":      ext,
    }


@app.post("/predict/{file_id}", tags=["Detection"])
async def predict(file_id: str, filename: str = "audio"):
    """
    Run deepfake detection on a previously uploaded file.
    Returns result, confidence, risk level, and visualization paths.
    """
    # Find uploaded file
    candidates = list(UPLOAD_DIR.glob(f"{file_id}.*"))
    if not candidates:
        raise HTTPException(status_code=404, detail="File not found. Please upload first.")

    audio_path = str(candidates[0])

    try:
        # Run detection
        result = detect(audio_path)

        # Generate waveform + spectrogram
        visuals = generate_visuals(audio_path, file_id)

        # Persist to DB
        save_analysis(
            file_id=file_id,
            filename=filename,
            result=result,
            waveform_path=visuals["waveform_path"],
            spec_path=visuals["spectrogram_path"],
        )

        return JSONResponse(content={
            **result,
            "file_id":         file_id,
            "waveform_path":   visuals["waveform_path"],
            "spectrogram_path": visuals["spectrogram_path"],
        })

    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Detection failed")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.get("/history", tags=["History"])
async def history(limit: int = 20):
    """Return the most recent analyses."""
    return get_recent_analyses(limit=limit)


@app.delete("/uploads/{file_id}", tags=["System"])
async def delete_upload(file_id: str):
    """Remove an uploaded file (cleanup)."""
    deleted = []
    for f in UPLOAD_DIR.glob(f"{file_id}.*"):
        f.unlink()
        deleted.append(str(f))
    for f in STATIC_DIR.glob(f"*{file_id}*"):
        f.unlink()
        deleted.append(str(f))
    return {"deleted": deleted}
