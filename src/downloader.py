"""
=============================================================================
FILE: src/downloader.py
WHAT THIS FILE DOES:
    Think of this file as our personal video fetcher! When you give it a YouTube
    link (like a podcast, gaming stream, sports match, or funny clip), this code
    uses `yt-dlp` to grab the video and audio cleanly from the internet.
    
    Why this is super smart for beginners:
    1. It can check YouTube's "Most Replayed" heatmap—meaning it knows where
       thousands of people rewound the video before we even start editing!
    2. If someone hands it a massive 5-hour stream, it doesn't waste 20 GB of
       your hard drive. It can download *just* the 1-minute highlight slice.
    3. It also extracts a clean 16kHz mono `.wav` audio track so our Whisper AI
       can "listen" and transcribe every word accurately.
=============================================================================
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
    """
    The Downloader class handles all network fetching, YouTube metadata parsing,
    and audio extraction for our video pipeline.
    """

    def __init__(self, download_dir: str = "temp_downloads"):
        """
        Sets up where temporary video and audio files should be saved.
        
        Arguments:
            download_dir: The folder name where files will be stored.
                          If this folder doesn't exist yet, we create it automatically.
        """
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def is_url(self, source: str) -> bool:
        """
        Checks whether the given source is an internet URL (http/https)
        or a file that already sits on your local computer.
        
        Arguments:
            source: A link like "https://youtube.com/..." or a file path like "my_video.mp4".
            
        Returns:
            True if it's a web link, False if it's a local file.
        """
        return source.startswith("http://") or source.startswith("https://")

    def sanitize_filename(self, name: str) -> str:
        """
        Cleans up a video title into a safe filename that won't confuse Windows, Mac, or Linux.
        
        Why this is needed:
            YouTube titles often have crazy characters like `|`, `/`, `:`, `?`, or emojis.
            If you try to name a file with a question mark on Windows, your computer gets mad!
            This function replaces those illegal characters with safe underscores.
            
        Arguments:
            name: The raw title string from YouTube.
            
        Returns:
            A clean, safe filename string (limited to 60 characters for safety).
        """
        return re.sub(r'[\/*?:"<>| ]', "_", name)[:60]

    def get_info(self, url: str) -> Dict[str, Any]:
        """
        Peeks at a YouTube video to grab its title, duration, author, and heatmap
        WITHOUT actually downloading the heavy video file.
        
        Why this is useful:
            It's lightning fast! You get all the details within a second before
            deciding what part to download.
            
        Arguments:
            url: The YouTube video or Shorts link.
            
        Returns:
            A dictionary containing all YouTube video metadata.
        """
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
        Extracts YouTube's "Most Replayed" graph data if available.
        
        What is a heatmap?
            Have you ever noticed those little wave graphs above the YouTube progress bar?
            The highest peaks represent the exact moments where thousands of viewers
            rewound the video or shared it. That's a goldmine for viral clipping!
            
        Arguments:
            info_dict: The metadata dictionary returned by `get_info()`.
            
        Returns:
            A list of dictionary objects with `start_time`, `end_time`, and a peak `value`:
            [{'start_time': 12.0, 'end_time': 18.0, 'value': 0.95}, ...]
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
        Downloads a video from YouTube (or verifies a local file) and saves it as high-def MP4.
        
        Cool Features:
            - Max resolution cap (defaults to 1080p, so you don't accidentally download 4K/8K files).
            - Best audio and video streams automatically merged into standard MP4.
            - `section` parameter: lets you download ONLY a specific time slice (e.g. 10:00 to 12:00)
              so you don't have to download an entire 4-hour live stream!
              
        Arguments:
            source: A YouTube URL or local file path.
            max_height: Maximum video height (e.g. 1080 for 1080p).
            section: Optional time range string like "05:00-06:00" or "*00:10:00-00:15:00".
            
        Returns:
            A tuple `(file_path, info_dict)` where `file_path` is the absolute path to the MP4.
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
        Pulls the sound out of a video file and saves it as a 16,000 Hz, 1-channel (mono) WAV file.
        
        Why this exact format?
            OpenAI's Whisper AI model was specifically trained on 16kHz mono audio.
            By converting to this clean standard first, speech transcription runs twice as fast
            and with far fewer misheard words!
            
        Arguments:
            video_path: Absolute path to the MP4 video.
            output_wav: Optional path for the resulting audio file.
            
        Returns:
            Absolute file path to the generated `.wav` audio file.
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
