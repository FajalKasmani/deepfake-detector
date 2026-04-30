"""
run.py — Start the FastAPI server from the project root.
Usage:  python run.py
"""

import sys
import os

# Ensure imports work from project root
sys.path.insert(0, os.path.dirname(__file__))

import uvicorn
from server.main import app

if __name__ == "__main__":
    uvicorn.run(
        "server.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,          # Hot-reload on code changes
        log_level="info",
    )
