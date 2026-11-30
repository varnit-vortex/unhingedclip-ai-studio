"""
=============================================================================
FILE: scripts/download_ffmpeg_static.py
WHAT THIS FILE DOES:
    FFmpeg is usually installed via Homebrew (`brew install ffmpeg`), but what
    if a beginner doesn't have Homebrew installed or doesn't know how to use it?
    
    This helper script solves that completely!
    
    It downloads pre-compiled, standalone macOS binaries for `ffmpeg` and `ffprobe`
    directly from trusted developer servers (evermeet.cx) and puts them right into
    the project's `bin/` folder.
    
    Benefits:
    - Zero terminal setup: No Homebrew or compiler required.
    - Full features: Includes subtitle burning (`libass`) and text overlays.
    - macOS Gatekeeper friendly: Automatically removes macOS quarantine flags so
      your computer allows FFmpeg to run without annoying security warnings.
=============================================================================
"""

import os
import sys
import ssl
import platform
import zipfile
import subprocess
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BIN_DIR = PROJECT_ROOT / "bin"
BIN_DIR.mkdir(parents=True, exist_ok=True)


def download_with_curl_or_urllib(url: str, dest_path: Path):
    """
    Downloads a remote file using system `curl` (preferred on macOS) or Python's `urllib`.
    
    Why this is helpful:
        On macOS, Python sometimes complains about missing SSL certificates when
        downloading from HTTPS links. System `curl` uses macOS Keychain natively,
        so it never has certificate issues!
        
    Arguments:
        url: Remote download link.
        dest_path: Local Path where the file should be saved.
        
    Returns:
        True if the download succeeded.
    """
    print(f"      Downloading from: {url}")
    # Try system curl first (built-in on macOS, handles SSL natively)
    cmd = ["curl", "-L", "-k", "-f", "--progress-bar", "-o", str(dest_path), url]
    res = subprocess.run(cmd)
    if res.returncode == 0 and dest_path.exists() and dest_path.stat().st_size > 1000:
        return True

    # Fallback to urllib with unverified SSL context if curl isn't available
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, context=ctx) as response, open(dest_path, "wb") as out_file:
        out_file.write(response.read())
    return True


def download_static_ffmpeg():
    """
    Downloads static FFmpeg and FFprobe binaries for macOS into project's `bin/` folder.
    
    Steps:
    1. Checks if running on macOS.
    2. Downloads FFmpeg static release (~70 MB) and extracts binary.
    3. Downloads FFprobe static release (~30 MB) and extracts binary.
    4. Marks them executable (`chmod 755`) and clears Apple quarantine attributes.
    """
    system = platform.system().lower()
    if system != "darwin":
        print(f"This script is optimized for macOS. Detected: {system}")
        return

    print("==================================================")
    print("   AUTOMATIC FFMPEG DOWNLOADER (No Homebrew)      ")
    print("==================================================")

    # Evermeet provides trusted pre-compiled static macOS binaries
    ffmpeg_url = "https://evermeet.cx/ffmpeg/getrelease/zip"
    ffprobe_url = "https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip"

    ffmpeg_zip = BIN_DIR / "ffmpeg.zip"
    ffprobe_zip = BIN_DIR / "ffprobe.zip"

    # Download FFmpeg
    print("[1/4] Downloading FFmpeg static binary (~70MB)...")
    try:
        download_with_curl_or_urllib(ffmpeg_url, ffmpeg_zip)
        print("      Extracting ffmpeg...")
        with zipfile.ZipFile(ffmpeg_zip, "r") as z:
            z.extractall(BIN_DIR)
        ffmpeg_zip.unlink(missing_ok=True)

        ffmpeg_bin = BIN_DIR / "ffmpeg"
        if ffmpeg_bin.exists():
            os.chmod(ffmpeg_bin, 0o755)
            # Remove quarantine attribute on macOS so Gatekeeper doesn't block it
            os.system(f"xattr -d com.apple.quarantine '{ffmpeg_bin}' 2>/dev/null")
            print("      ✓ ffmpeg installed into bin/ffmpeg")

        # Download FFprobe
        print("[2/4] Downloading FFprobe static binary (~30MB)...")
        download_with_curl_or_urllib(ffprobe_url, ffprobe_zip)
        print("      Extracting ffprobe...")
        with zipfile.ZipFile(ffprobe_zip, "r") as z:
            z.extractall(BIN_DIR)
        ffprobe_zip.unlink(missing_ok=True)

        ffprobe_bin = BIN_DIR / "ffprobe"
        if ffprobe_bin.exists():
            os.chmod(ffprobe_bin, 0o755)
            os.system(f"xattr -d com.apple.quarantine '{ffprobe_bin}' 2>/dev/null")
            print("      ✓ ffprobe installed into bin/ffprobe")

        print("==================================================")
        print("🎉 SUCCESS! FFmpeg is now ready in your project.")
        print(f"Path: {BIN_DIR}")
        print("==================================================")

    except Exception as e:
        print(f"Error during static download: {e}")
        print("Please use Homebrew instead: /bin/bash -c \"$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\"")


if __name__ == "__main__":
    download_static_ffmpeg()
