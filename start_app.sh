#!/usr/bin/env bash
# ==============================================================================
#                 UNHINGEDCLIP AI STUDIO - NATIVE LAUNCHER
#             Autonomous AI Video Clipping & Shorts Lab (v2.4 Pro)
# ==============================================================================
# WHAT THIS SCRIPT DOES:
#   Think of this file as the "One-Click Turnkey Ignition Key"!
#   Instead of typing 5 different commands to set up Python, check your ports,
#   and open your browser, you just double-click or run `./start_app.sh`.
#
#   Here is what it does automatically for you:
#   1. Finds the directory where this project lives.
#   2. Checks if your Python virtual environment (`venv`) exists (creates one if missing).
#   3. Finds where `ffmpeg` is installed on your Mac.
#   4. Makes sure all required folders (`output/`, `temp_downloads/`, `web/data/`) exist.
#   5. Frees up port 8000 if an old crashed process was holding onto it.
#   6. Launches the web server and automatically opens http://localhost:8000 in your browser!
# ==============================================================================

set -e

# Find the exact folder where this script is saved
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

PORT=8000
VENV_PYTHON="$DIR/venv/bin/python3"
SERVER_SCRIPT="$DIR/web/server.py"

echo ""
echo "  \033[1;36m=================================================================\033[0m"
echo "  \033[1;35m      ✂️   UNHINGEDCLIP AI STUDIO - INITIALIZING LOCAL SERVER     \033[0m"
echo "  \033[1;36m=================================================================\033[0m"
echo ""

# 1. Environment & Python Validation: ensure virtualenv exists
if [ ! -f "$VENV_PYTHON" ]; then
    echo "  \033[1;31m[ERROR]\033[0m Virtualenv python not found at $VENV_PYTHON"
    echo "  Creating venv..."
    python3 -m venv "$DIR/venv"
fi

# 2. Check FFmpeg: make sure video editing binary is available
FFMPEG_BIN="/opt/homebrew/bin/ffmpeg"
if [ ! -f "$FFMPEG_BIN" ]; then
    if command -v ffmpeg >/dev/null 2>&1; then
        FFMPEG_BIN="$(command -v ffmpeg)"
    else
        echo "  \033[1;33m[WARNING]\033[0m FFmpeg not found in standard paths. Installing or configuring recommended."
    fi
fi
echo "  \033[1;32m✓\033[0m FFmpeg Engine: $FFMPEG_BIN"
echo "  \033[1;32m✓\033[0m Python Engine: $VENV_PYTHON"

# 3. Create Required Dirs: ensure temporary and output storage exists
mkdir -p "$DIR/output" "$DIR/temp_downloads" "$DIR/web/data" "$DIR/web/static"

# 4. Clear any stale process occupying PORT 8000 so the server starts cleanly
STALE_PID=$(lsof -ti :$PORT 2>/dev/null || true)
if [ -n "$STALE_PID" ]; then
    echo "  \033[1;33m!\033[0m Port $PORT was occupied by PID $STALE_PID. Freeing port..."
    kill -9 $STALE_PID 2>/dev/null || true
    sleep 1
fi

# 5. Launch UnhingedClip Server
echo "  \033[1;32m✓\033[0m Launching Studio Server on http://localhost:$PORT ..."
echo ""
echo "  \033[1;32m=================================================================\033[0m"
echo "  \033[1;37m  🚀 STUDIO LIVE: \033[1;36mhttp://localhost:$PORT\033[0m"
echo "  \033[1;30m  Press [CTRL + C] anytime to stop the server.\033[0m"
echo "  \033[1;32m=================================================================\033[0m"
echo ""

# Automatically open default web browser on macOS to localhost:8000
if command -v open >/dev/null 2>&1; then
    (sleep 1 && open "http://localhost:$PORT") >/dev/null 2>&1 &
fi

# Hand over process execution to Python web server
exec "$VENV_PYTHON" "$SERVER_SCRIPT"
