"""
=============================================================================
FILE: src/gaming_layout.py
WHAT THIS FILE DOES:
    Ever watched a gaming Reel on your phone where the game map, health bar,
    or the streamer's face was awkwardly cut off? That looks amateur!
    
    This file is our "Intelligent Layout Engine". It knows how to take any
    gameplay video and arrange it perfectly for mobile screens:
    
    1. Streamer Facecam Pinning:
       Pins the streamer's camera to the top (1080x960) with AMD FidelityFX CAS
       sharpening, while putting the action-packed gameplay below.
    2. Comparison Stacking (e.g. GTA 5 vs GTA 6):
       When a video shows two games side-by-side (Left vs Right), it slices and
       stacks them vertically: Left Game on TOP, Right Game on BOTTOM.
       Zero stretching, zero distortion!
    3. Ambient Background Expansion:
       When you want to show the full 16:9 screen without losing a single pixel of
       game UI, it centers the game cleanly over a matching animated blurred background.
=============================================================================
"""

import os
import subprocess
import json
from typing import Dict, Any, Tuple, Optional


class GamingLayoutEngine:
    """
    Builds dynamic FFmpeg filtergraphs tailored specifically for gaming content,
    comparison clips, and streamer facecam layouts.
    """

    def __init__(self, ffmpeg_bin: str = "/opt/homebrew/bin/ffmpeg"):
        """
        Initializes the layout engine with an FFmpeg executable.
        
        Arguments:
            ffmpeg_bin: Path to the FFmpeg binary on the machine.
        """
        self.ffmpeg_bin = ffmpeg_bin

    def detect_stream_layout(self, video_path: str, sample_time: float = 10.0) -> Dict[str, Any]:
        """
        Inspects the dimensions and layout of an input video using `ffprobe`.
        
        Why this helps beginners:
            Instead of manually telling the script "Hey, this video is 1920x1080",
            this function automatically asks the video file what its width and height are!
            If it's already vertical, it recommends native vertical mode; if it's wide horizontal,
            it recommends a streamer split or comparison layout.
            
        Arguments:
            video_path: File path to the video.
            sample_time: Seconds into the video to sample (default: 10.0s).
            
        Returns:
            A dictionary with metadata:
            {
                "source_width": 1920,
                "source_height": 1080,
                "has_side_by_side": False,
                "recommended_mode": "streamer_split"
            }
        """
        probe_cmd = [
            "/opt/homebrew/bin/ffprobe", "-v", "error",
            "-show_entries", "stream=width,height,duration,r_frame_rate",
            "-of", "json", video_path
        ]
        try:
            res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
            info = json.loads(res.stdout)
            stream = info["streams"][0]
            w = int(stream["width"])
            h = int(stream["height"])
        except Exception:
            w, h = 1920, 1080

        return {
            "source_width": w,
            "source_height": h,
            "has_side_by_side": False,
            "recommended_mode": "streamer_split" if w >= h else "vertical_native"
        }

    def build_stacked_comparison_filter(self, w: int = 1920, h: int = 1080) -> str:
        """
        Generates an FFmpeg filter for Side-by-Side comparison videos (e.g. "2013 vs 2026").
        
        How it works:
            1. Crops the left half of the wide screen (Left Game) -> scales to 1080x960.
            2. Crops the right half of the wide screen (Right Game) -> scales to 1080x960.
            3. Vertically stacks them: Left Game on Top, Right Game on Bottom!
            
        Arguments:
            w: Source video width in pixels (e.g. 1920).
            h: Source video height in pixels (e.g. 1080).
            
        Returns:
            An FFmpeg `-filter_complex` string snippet.
        """
        half_w = w // 2
        return (
            f"[0:v]crop={half_w}:{h}:0:0,scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[left_top];"
            f"[0:v]crop={half_w}:{h}:{half_w}:0,scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[right_bot];"
            f"[left_top][right_bot]vstack=inputs=2[outv]"
        )

    def build_streamer_split_filter(self, cam_crop: str, game_crop: Optional[str] = None) -> str:
        """
        Generates an FFmpeg filter for standard 2-tier streamer reaction reels.
        
        The Structure:
            - Top Tier (1080x960): Streamer's facecam with AMD FidelityFX CAS sharpening
              so the creator's facial expressions look super sharp and clear on phones.
            - Bottom Tier (1080x960): The gameplay footage.
            - Divider: A clean 4-pixel divider line separating the two tiers.
            
        Arguments:
            cam_crop: FFmpeg crop parameters for where the streamer facecam is located.
            game_crop: Optional crop parameters for the gameplay.
            
        Returns:
            An FFmpeg filter string.
        """
        return (
            f"[0:v]{cam_crop},scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,cas=0.75[top_cam];"
            f"[1:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960[bot_game];"
            f"[top_cam][bot_game]vstack=inputs=2[stacked];"
            f"[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill[outv]"
        )

    def build_ambient_fullbleed_filter(self) -> str:
        """
        Generates an FFmpeg filter for full 16:9 gameplay without cutting off HUD or UI.
        
        Why this is useful:
            Sometimes a game has critical UI on the very edge of the screen (like ammo,
            health, or a mini-map). If you crop it to 9:16, that UI disappears.
            This filter puts a color-matched blurred version of the game in the background
            to fill the 9:16 mobile canvas, while placing the full uncropped game in the center!
            
        Returns:
            An FFmpeg filter string.
        """
        return (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:5[bg];"
            "[0:v]scale=1080:-2:flags=lanczos[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[outv]"
        )


# Global singleton instance ready for use across modules
gaming_engine = GamingLayoutEngine()
