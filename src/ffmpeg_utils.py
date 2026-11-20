"""
FFmpeg Resolver Utility: Detects system FFmpeg or project local bin/ffmpeg,
and inspects compiled filter capabilities (libass, drawtext, etc.).
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Tuple, Optional, Dict


def get_ffmpeg_paths(custom_bin_dir: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """
    Find ffmpeg and ffprobe executables in:
    1. custom_bin_dir (if provided)
    2. Project local 'bin/' directory (takes priority for full static build)
    3. Common macOS Homebrew / system paths
    4. System PATH
    """
    project_root = Path(__file__).resolve().parent.parent
    local_bin = project_root / "bin"

    search_dirs = []
    if custom_bin_dir and os.path.exists(custom_bin_dir):
        search_dirs.append(Path(custom_bin_dir))
    if local_bin.exists():
        search_dirs.append(local_bin)

    # Common macOS standard locations
    search_dirs.extend([
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/bin")
    ])

    ffmpeg_path = None
    ffprobe_path = None

    # Check search dirs first
    for sdir in search_dirs:
        ff = sdir / "ffmpeg"
        fp = sdir / "ffprobe"
        if ffmpeg_path is None and ff.is_file() and os.access(ff, os.X_OK):
            ffmpeg_path = str(ff)
        if ffprobe_path is None and fp.is_file() and os.access(fp, os.X_OK):
            ffprobe_path = str(fp)

    # Fallback to shutil.which PATH lookup
    if ffmpeg_path is None:
        ffmpeg_path = shutil.which("ffmpeg")
    if ffprobe_path is None:
        ffprobe_path = shutil.which("ffprobe")

    return ffmpeg_path, ffprobe_path


def check_ffmpeg_filters(ffmpeg_bin: Optional[str]) -> Dict[str, bool]:
    """Check if ffmpeg has drawtext, ass, and subtitles filters compiled."""
    if not ffmpeg_bin or not os.path.exists(ffmpeg_bin):
        return {"drawtext": False, "ass": False, "subtitles": False, "overlay": False}

    try:
        res = subprocess.run([ffmpeg_bin, "-filters"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        out = res.stdout.lower()
        return {
            "drawtext": "drawtext" in out,
            "ass": (" ass " in out or " ass\n" in out or "\tass " in out),
            "subtitles": "subtitles" in out,
            "overlay": "overlay" in out
        }
    except Exception:
        return {"drawtext": False, "ass": False, "subtitles": False, "overlay": True}
