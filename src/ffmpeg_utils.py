"""
=============================================================================
FILE: src/ffmpeg_utils.py
WHAT THIS FILE DOES:
    FFmpeg is the super-fast command-line engine that actually cuts, crops,
    burns subtitles, and mixes audio for our videos.
    
    This helper file acts like a friendly system detective:
    1. It automatically tracks down where `ffmpeg` and `ffprobe` live on your
       computer (checking your local project bin, Homebrew, macOS paths, or system PATH).
    2. It checks what superpowers your installed FFmpeg version has—like whether
       it can draw text banners (`drawtext`) or burn animated karaoke subtitles (`libass`).
    
    Why is this great for beginners?
    You never need to manually hardcode weird command paths like `/opt/homebrew/bin/ffmpeg`.
    This file figures it all out silently for you!
=============================================================================
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Tuple, Optional, Dict


def get_ffmpeg_paths(custom_bin_dir: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """
    Finds the exact file paths for `ffmpeg` and `ffprobe` on your machine.
    
    How it works:
        We look in a sequence of smart places:
        1. A custom folder you passed in (if any).
        2. Our project's own `bin/` directory (where a pre-compiled static FFmpeg can live).
        3. Standard Mac & Linux locations (like `/opt/homebrew/bin` on Apple Silicon Macs
           or `/usr/local/bin` on Intel Macs).
        4. Standard system environment PATH (via `shutil.which`).
        
    Arguments:
        custom_bin_dir: An optional custom directory path to look into first.
        
    Returns:
        A tuple `(ffmpeg_path, ffprobe_path)` containing string file paths,
        or `None` if they couldn't be found anywhere.
    """
    project_root = Path(__file__).resolve().parent.parent
    local_bin = project_root / "bin"

    search_dirs = []
    if custom_bin_dir and os.path.exists(custom_bin_dir):
        search_dirs.append(Path(custom_bin_dir))
    if local_bin.exists():
        search_dirs.append(local_bin)

    # Common macOS standard locations (Homebrew on M1/M2/M3/M4 is /opt/homebrew/bin)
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

    # Fallback to general system PATH lookup
    if ffmpeg_path is None:
        ffmpeg_path = shutil.which("ffmpeg")
    if ffprobe_path is None:
        ffprobe_path = shutil.which("ffprobe")

    return ffmpeg_path, ffprobe_path


def check_ffmpeg_filters(ffmpeg_bin: Optional[str]) -> Dict[str, bool]:
    """
    Inspects your installed FFmpeg to see what video filters are compiled in.
    
    Why this is helpful:
        Different FFmpeg builds come with different capabilities. Some have
        subtitle burning (`libass`), some have text rendering (`drawtext`), and
        some don't. By checking ahead of time, our editor knows whether to draw
        cool karaoke captions or use a clean fallback without crashing!
        
    Arguments:
        ffmpeg_bin: The full path to the `ffmpeg` executable on your system.
        
    Returns:
        A dictionary showing True/False for each filter:
        {
            "drawtext": True/False,  # Can we write text directly onto video frames?
            "ass": True/False,       # Can we render fancy styled .ass subtitles?
            "subtitles": True/False, # Can we burn standard subtitles?
            "overlay": True/False    # Can we paste pictures/video layers on top?
        }
    """
    if not ffmpeg_bin or not os.path.exists(ffmpeg_bin):
        return {"drawtext": False, "ass": False, "subtitles": False, "overlay": False}

    try:
        # Ask FFmpeg to list all available filters it was compiled with
        res = subprocess.run([ffmpeg_bin, "-filters"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        out = res.stdout.lower()
        return {
            "drawtext": "drawtext" in out,
            "ass": (" ass " in out or " ass\n" in out or "\tass " in out),
            "subtitles": "subtitles" in out,
            "overlay": "overlay" in out
        }
    except Exception:
        # Safe fallback if running the command encountered an error
        return {"drawtext": False, "ass": False, "subtitles": False, "overlay": True}
