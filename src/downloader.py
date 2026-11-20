"""
Downloader Module: Handles video stream downloads and YouTube Heatmap extraction via yt-dlp.
"""

import os
import re
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from src.ffmpeg_utils import get_ffmpeg_paths

try:
    import yt_dlp
except ImportError:
    yt_dlp = None


class Downloader:
    def __init__(self, download_dir: str = "temp_downloads"):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def is_url(self, source: str) -> bool:
        """Check if source is a URL or local file path."""
        return source.startswith("http://") or source.startswith("https://")

    def sanitize_filename(self, name: str) -> str:
        """Sanitize title for safe filesystem storage."""
        return re.sub(r'[\/*?:"<>| ]', "_", name)[:60]

    def get_info(self, url: str) -> Dict[str, Any]:
        """Fetch video metadata and storyboard/heatmap without downloading."""
        if not yt_dlp:
            raise ImportError("yt-dlp is not installed. Run: pip install -r requirements.txt")

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(url, download=False)

    def extract_heatmap(self, info_dict: Dict[str, Any]) -> List[Dict[str, float]]:
        """
        Extract 'Most Replayed' heatmap graph data if available.
        Format: [{'start_time': float, 'end_time': float, 'value': float}, ...]
        """
        heatmap_data = []
        raw_heatmap = info_dict.get("heatmap")
        if raw_heatmap and isinstance(raw_heatmap, list):
            for point in raw_heatmap:
                heatmap_data.append({
                    "start_time": float(point.get("start_time", 0.0)),
                    "end_time": float(point.get("end_time", 0.0)),
                    "value": float(point.get("value", 0.0))
                })
        return heatmap_data

    def download(self, source: str, max_height: int = 1080, section: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Download video (or verify local file) and return (file_path, info_dict).
        Supports section downloading (e.g. section='*00:10:00-00:15:00') for massive multi-hour live streams.
        """
        if not self.is_url(source):
            if not os.path.exists(source):
                raise FileNotFoundError(f"Local file not found: {source}")
            # Mock minimal info dict for local file
            title = Path(source).stem
            return os.path.abspath(source), {"title": title, "duration": None, "heatmap": []}

        if not yt_dlp:
            raise ImportError("yt-dlp is not installed. Run: pip install -r requirements.txt")

        # Configure yt-dlp to download best video <= max_height + best audio merged to mp4
        output_template = str(self.download_dir / "%(id)s_%(title).50s.%(ext)s")
        ydl_opts = {
            "format": f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/best[height<={max_height}][ext=mp4]/best",
            "outtmpl": output_template,
            "merge_output_format": "mp4",
            "quiet": False,
            "no_warnings": True,
        }

        # Enable fast section downloading if specified (saves downloading 20+ GB multi-hour streams)
        if section:
            print(f"[Downloader] Stream is large! Fast-downloading ONLY section: {section}")
            from yt_dlp.utils import download_range_func
            # Parse section like "10:00-15:00" or "*00:10:00-00:15:00"
            clean_sec = section.lstrip("*")
            parts = clean_sec.split("-")
            if len(parts) == 2:
                def to_sec(t_str):
                    sub = t_str.strip().split(":")
                    if len(sub) == 3:
                        return int(sub[0])*3600 + int(sub[1])*60 + float(sub[2])
                    elif len(sub) == 2:
                        return int(sub[0])*60 + float(sub[1])
                    return float(sub[0])
                start_s = to_sec(parts[0])
                end_s = to_sec(parts[1])
                ydl_opts["download_ranges"] = download_range_func(None, [(start_s, end_s)])
                ydl_opts["force_keyframes_at_cuts"] = True

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source, download=True)
            filename = ydl.prepare_filename(info)
            # When merged to mp4, filename might change extension
            base, _ = os.path.splitext(filename)
            mp4_file = f"{base}.mp4"
            final_path = mp4_file if os.path.exists(mp4_file) else filename

            return os.path.abspath(final_path), info

    def extract_audio(self, video_path: str, output_wav: Optional[str] = None) -> str:
        """
        Extract clean 16kHz mono WAV audio stream from video for Whisper & Loudness analysis.
        """
        if not output_wav:
            output_wav = str(Path(video_path).with_suffix(".analysis.wav"))

        if os.path.exists(output_wav):
            return output_wav

        ffmpeg_bin, _ = get_ffmpeg_paths()
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg executable not found. Install it via Homebrew or place in bin/ffmpeg")

        cmd = [
            ffmpeg_bin, "-y",
            "-i", video_path,
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            output_wav
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg audio extraction failed: {res.stderr}")

        return output_wav
