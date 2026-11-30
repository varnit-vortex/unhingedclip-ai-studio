"""
=============================================================================
FILE: src/editor.py
WHAT THIS FILE DOES:
    This is our automated digital video editing suite!
    
    If `clipper.py` is the director deciding *which* part of the video is viral,
    `editor.py` is the video editor sitting at the editing desk actually cutting,
    cropping, color-grading, and adding special effects using FFmpeg.
    
    Here are the cool things it does:
    1. 9:16 Vertical Reframing: Takes standard horizontal (16:9) PC/console video
       and turns it into vertical mobile video (1080x1920) for Instagram Reels,
       TikTok, and YouTube Shorts.
    2. Split-Screen Stacking: Puts gameplay on top (1080x960) and streamer reaction
       on the bottom (1080x960) with a sleek divider line.
    3. Karaoke-Style Captions: Generates `.ass` subtitle files that light up words
       in electric yellow one-by-one as the creator speaks!
    4. Attention-Grabbing Hook Banners: Displays a punchy hook banner for the first
       3.5 seconds to hook scrolling viewers before they swipe away.
    5. Audio Mastering (-14 LUFS): Automatically levels out volume so it's never
       too quiet or painfully loud, hitting the exact loudness standard used by
       Instagram and TikTok.
=============================================================================
"""

import os
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from src.ffmpeg_utils import get_ffmpeg_paths, check_ffmpeg_filters


class Editor:
    """
    The Editor class handles FFmpeg command generation, filter chaining,
    subtitle synthesis, and final video rendering.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initializes the video editor with pipeline configurations.
        
        Arguments:
            config: The parsed dictionary from `config.yaml` containing video,
                    subtitle, and hook banner styling options.
        """
        self.config = config
        self.video_cfg = config.get("video", {})
        self.sub_cfg = config.get("subtitles", {})
        self.hook_cfg = config.get("hook_banner", {})
        self.ffmpeg_bin, self.ffprobe_bin = get_ffmpeg_paths()
        self.capabilities = check_ffmpeg_filters(self.ffmpeg_bin)

    def _escape_drawtext(self, text: str) -> str:
        """
        Safely escapes special characters for FFmpeg's `drawtext` video filter.
        
        Why this is needed:
            FFmpeg has a very particular filter syntax. If your hook text has a colon `:`,
            a backslash `\\`, or an apostrophe `'`, FFmpeg will think it's a command parameter
            and crash! This helper escapes them with backslashes so the text renders cleanly.
            
        Arguments:
            text: Raw hook text string (e.g. "Wait: don't swipe!").
            
        Returns:
            Properly escaped text string ready for FFmpeg.
        """
        # Replace backslash first so we don't double-escape later backslashes
        text = text.replace('\\', r'\\')
        # Escape colons, apostrophes, and percent signs
        text = text.replace(':', r'\:')
        text = text.replace("'", r"\'")
        text = text.replace("%", r"\%")
        return text

    def generate_ass_subtitles(
        self,
        words: List[Dict[str, Any]],
        start_offset: float,
        duration: float,
        output_ass_path: str
    ) -> str:
        """
        Creates an Advanced SubStation Alpha (`.ass`) file with dynamic word-by-word highlights.
        
        How it works:
            1. We filter the spoken words down to just this clip's time range.
            2. We convert absolute timestamps into relative clip timestamps (starting at 0:00).
            3. We group words into small digestible chunks (e.g. 3-4 words at a time).
            4. For each word in a chunk, we generate a dialogue event where the active word
               gets styled with a bright yellow highlight and a subtle pop scale!
               
        Arguments:
            words: Word-level timestamp dictionaries from Whisper AI.
            start_offset: Timestamp in seconds where the clip starts in the original video.
            duration: Total duration of the clip in seconds.
            output_ass_path: File path where the `.ass` subtitle file should be written.
            
        Returns:
            The path to the saved `.ass` file.
        """
        font_name = self.sub_cfg.get("font_name", "Arial")
        font_size = self.sub_cfg.get("font_size", 18)
        primary_color = self.sub_cfg.get("primary_color", "&H00FFFFFF")     # White
        highlight_color = self.sub_cfg.get("highlight_color", "&H0000FFFF") # Yellow
        outline_color = self.sub_cfg.get("outline_color", "&H00000000")     # Black
        outline_w = self.sub_cfg.get("outline_width", 3.5)
        shadow_w = self.sub_cfg.get("shadow_width", 1.5)
        alignment = self.sub_cfg.get("alignment", 2)
        margin_v = self.sub_cfg.get("margin_v", 180)
        words_per_group = self.sub_cfg.get("words_per_group", 4)

        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary_color},{highlight_color},{outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,{outline_w},{shadow_w},{alignment},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        # Filter words within segment window and adjust to clip relative timestamps
        clip_words = []
        clip_end = start_offset + duration

        for w in words:
            if w["end"] >= start_offset and w["start"] <= clip_end:
                rel_start = max(0.0, w["start"] - start_offset)
                rel_end = min(duration, w["end"] - start_offset)
                if rel_end > rel_start:
                    clip_words.append({
                        "word": w["word"].strip(),
                        "start": rel_start,
                        "end": rel_end
                    })

        def to_ass_time(sec: float) -> str:
            """Formats seconds into ASS timestamp format: H:MM:SS.cs"""
            h = int(sec // 3600)
            m = int((sec % 3600) // 60)
            s = int(sec % 60)
            cs = int(round((sec - int(sec)) * 100))
            if cs >= 100:
                cs = 99
            return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

        events = []

        # Group words into chunks of `words_per_group`
        for i in range(0, len(clip_words), words_per_group):
            group = clip_words[i : i + words_per_group]
            if not group:
                continue

            # For each word in group, create an event where that word is highlighted
            for active_idx, active_word in enumerate(group):
                ev_start = to_ass_time(active_word["start"])
                ev_end = to_ass_time(active_word["end"])

                # Build line text
                line_parts = []
                for idx, w in enumerate(group):
                    clean_w = w["word"].upper()
                    if idx == active_idx:
                        # Highlighted active word with yellow color and slight bold pulse
                        line_parts.append(r"{\c" + highlight_color + r"\fscx108\fscy108}" + clean_w + r"{\fscx100\fscy100\c" + primary_color + r"}")
                    else:
                        line_parts.append(clean_w)

                dialogue_text = " ".join(line_parts)
                events.append(f"Dialogue: 0,{ev_start},{ev_end},Default,,0,0,0,,{dialogue_text}")

        with open(output_ass_path, "w", encoding="utf-8") as f:
            f.write(header + "\n".join(events) + "\n")

        return output_ass_path

    def render_single_reel(
        self,
        input_video: str,
        start_time: float,
        duration: float,
        output_path: str,
        hook_text: str,
        ass_path: Optional[str] = None,
        layout_mode: Optional[str] = None
    ) -> str:
        """
        Renders a complete 9:16 vertical Reel from a single source video.
        
        Layout Options:
            1. 'streamer': The standard viral gaming format! Top half shows the full 16:9
               gameplay screen without cropping off any UI or minimaps, while the bottom half
               crops into the streamer's facecam with sharpening filters.
            2. 'fullscreen': Crops the center 9:16 rectangle for full edge-to-edge mobile action.
            3. 'blur': Centers the 16:9 video with a stylish blurred background.
            
        Arguments:
            input_video: Path to the downloaded source video.
            start_time: Cut start point in seconds.
            duration: Length of the clip in seconds.
            output_path: File path where the rendered MP4 will be saved.
            hook_text: Text displayed on the top hook banner.
            ass_path: Optional path to an `.ass` subtitle file to burn onto the video.
            layout_mode: Optional layout override ('streamer', 'fullscreen', or 'blur').
            
        Returns:
            The path to the finished vertical MP4 video.
        """
        target_w = self.video_cfg.get("target_width", 1080)
        target_h = self.video_cfg.get("target_height", 1920)
        fps = self.video_cfg.get("target_fps", 30)
        crf = self.video_cfg.get("crf", 17)
        preset = self.video_cfg.get("preset", "fast")
        lufs = self.video_cfg.get("target_lufs", -14.0)
        mode = layout_mode or self.video_cfg.get("layout_mode", "streamer")

        filters = []

        if mode == "streamer":
            # 2-Tier Streamer Cam + Game Screen Stacking (The Industry-Standard Viral Format!)
            # Top 50% (1080x960): 100% Full Uncropped 16:9 Game Screen (scaled cleanly over ambient matching blur, ZERO edges or text cut off!)
            # Bottom 50% (1080x960): Streamer Facecam (AMD FidelityFX CAS Sharpening + FSPP Deblocking for crisp pixel clarity!)
            filters.append(
                f"[0:v]split=4[g_src][g_bg][s_src][s_bg];"
                f"[g_bg]scale={target_w}:{target_h//2}:force_original_aspect_ratio=increase,crop={target_w}:{target_h//2},boxblur=30:5,eq=brightness=-0.25[top_bg];"
                f"[g_src]scale={target_w}:-2:flags=lanczos[top_fg];"
                f"[top_bg][top_fg]overlay=0:({target_h//2}-h)/2[top_comp];"
                f"[s_bg]crop=340:210:35:465,scale={target_w}:{target_h//2}:force_original_aspect_ratio=increase,crop={target_w}:{target_h//2},boxblur=30:5,eq=brightness=-0.35[bot_bg];"
                f"[s_src]crop=340:210:35:465,fspp=5:0,scale={target_w}:-2:flags=lanczos+accurate_rnd,cas=0.80,unsharp=5:5:1.2:5:5:0.3,eq=contrast=1.08:saturation=1.12[bot_fg];"
                f"[bot_bg][bot_fg]overlay=(W-w)/2:(H-h)/2[bot_comp];"
                f"[top_comp][bot_comp]vstack[stacked];"
                f"[stacked]drawbox=x=0:y={target_h//2 - 2}:w={target_w}:h=4:color=white@0.9:t=fill[base_comp]"
            )
        elif mode == "fullscreen":
            # 100% Edge-to-edge full mobile screen fill. No black or blurred bars!
            # Uses high-fidelity Lanczos scaling for razor-sharp gaming details.
            filters.append(
                f"[0:v]crop=ih*9/16:ih:(iw-ow)/2:0,scale={target_w}:{target_h}:flags=lanczos[base_comp]"
            )
        else:
            # Blurred background letterbox fallback
            filters.append(
                f"[0:v]split=2[bg_raw][fg_raw];"
                f"[bg_raw]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{target_h},boxblur=25:5,eq=brightness=-0.15[bg];"
                f"[fg_raw]scale={target_w}:-2:flags=lanczos[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2[base_comp]"
            )

        current_v = "base_comp"

        # Transformative Color Micro-shift & Pop
        filters.append(f"[{current_v}]eq=contrast=1.05:saturation=1.08:gamma=1.00[graded]")
        current_v = "graded"

        # Hook Banner Overlay (First 3.5s)
        if hook_text and self.hook_cfg.get("enabled", True):
            if self.capabilities.get("drawtext"):
                escaped_hook = self._escape_drawtext(hook_text)
                hook_dur = self.hook_cfg.get("duration_sec", 3.5)
                font_size = self.hook_cfg.get("font_size", 42)
                y_pos = self.hook_cfg.get("y_position", 180)
                font_file = self.hook_cfg.get("font_file", "")
                font_clause = f":fontfile='{font_file}'" if font_file and os.path.exists(font_file) else ""

                hook_filter = (
                    f"[{current_v}]drawtext=text='{escaped_hook}'{font_clause}:"
                    f"fontsize={font_size}:fontcolor=white:x=(w-text_w)/2:y={y_pos}:"
                    f"box=1:boxcolor=black@0.80:boxborderw=16:"
                    f"enable='between(t,0,{hook_dur})'[with_hook]"
                )
                filters.append(hook_filter)
                current_v = "with_hook"
            else:
                print("[Editor] Notice: Active FFmpeg lacks 'drawtext' filter. Skipping text banner overlay.")

        # ASS Subtitles Burn-in
        if ass_path and os.path.exists(ass_path) and self.sub_cfg.get("enabled", True):
            escaped_ass = ass_path.replace("\\", "/").replace(":", r"\:")
            if self.capabilities.get("ass"):
                filters.append(f"[{current_v}]ass='{escaped_ass}'[v_out]")
                current_v = "v_out"
            elif self.capabilities.get("subtitles"):
                filters.append(f"[{current_v}]subtitles='{escaped_ass}'[v_out]")
                current_v = "v_out"
            else:
                print(f"[Editor] Notice: Active FFmpeg lacks 'libass/subtitles' filter.")
                print(f"         Subtitles file saved separately at: {ass_path}")
                print(f"         Tip: Run 'python3 scripts/download_ffmpeg_static.py' to enable caption burn-in!")
                filters.append(f"[{current_v}]null[v_out]")
                current_v = "v_out"
        else:
            filters.append(f"[{current_v}]null[v_out]")
            current_v = "v_out"

        filter_complex_str = ";".join(filters)

        # Audio Normalization to -14 LUFS
        a_filter = f"loudnorm=I={lufs}:LRA=11:TP=-1.5"

        ff_bin = self.ffmpeg_bin or "ffmpeg"
        cmd = [
            ff_bin, "-y",
            "-ss", str(start_time),
            "-t", str(duration),
            "-i", input_video,
            "-filter_complex", filter_complex_str,
            "-map", f"[{current_v}]",
            "-map", "0:a?",
            "-af", a_filter,
            "-c:v", self.video_cfg.get("video_codec", "libx264"),
            "-preset", preset,
            "-crf", str(crf),
            "-r", str(fps),
            "-pix_fmt", "yuv420p",
            "-c:a", self.video_cfg.get("audio_codec", "aac"),
            "-b:a", self.video_cfg.get("audio_bitrate", "192k"),
            output_path
        ]

        print(f"[Editor] Executing single-mode FFmpeg rendering for {output_path}...")
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg single render failed:\n{res.stderr}")

        return output_path

    def render_split_screen(
        self,
        top_video: str,
        top_start: float,
        bottom_video: str,
        bottom_start: float,
        duration: float,
        output_path: str,
        hook_text: str,
        ass_path: Optional[str] = None
    ) -> str:
        """
        Combines TWO different videos into a synchronized 9:16 vertical split-screen!
        
        The Layout Breakdown:
            - Top Half (1080x960): Gameplay footage (e.g. GTA 6 heist or driving)
            - Bottom Half (1080x960): Reaction footage (e.g. IShowSpeed / Kai Cenat / streamer)
            - Center Divider: A crisp, subtle neon/white hairline divider separating the two views.
            - Audio Mix: Intelligently balances both audio tracks (prioritizes streamer mic
              at 100% volume while keeping in-game sound effects at 50% volume so voices stay clear).
            - Mastering: Final combined audio is mastered to -14 LUFS loudness standard.
            
        Arguments:
            top_video: File path to the gameplay video.
            top_start: Start timestamp in seconds for the top video.
            bottom_video: File path to the reaction video.
            bottom_start: Start timestamp in seconds for the bottom video.
            duration: Total duration of the split-screen reel (e.g. 30.0s).
            output_path: File path where the rendered MP4 should be saved.
            hook_text: Text displayed on the top hook banner.
            ass_path: Optional path to an `.ass` subtitle file to burn onto the video.
            
        Returns:
            The path to the finished split-screen MP4 video.
        """
        target_w = self.video_cfg.get("target_width", 1080)
        target_h = self.video_cfg.get("target_height", 1920)
        half_h = target_h // 2  # 960
        fps = self.video_cfg.get("target_fps", 30)
        crf = self.video_cfg.get("crf", 19)
        preset = self.video_cfg.get("preset", "fast")
        lufs = self.video_cfg.get("target_lufs", -14.0)

        filters = []

        # 1. Scale & Crop Top Video to 1080x960 with Lanczos Sharpness
        filters.append(
            f"[0:v]scale={target_w}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={target_w}:{half_h},setsar=1[top]"
        )

        # 2. Scale & Crop Bottom Video to 1080x960 with Lanczos Sharpness
        filters.append(
            f"[1:v]scale={target_w}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={target_w}:{half_h},setsar=1[bottom]"
        )

        # 3. Stack vertically
        filters.append("[top][bottom]vstack=inputs=2[stacked]")
        current_v = "stacked"

        # 4. Transformative Color Micro-shift & Anti-fingerprint
        filters.append(f"[{current_v}]eq=contrast=1.03:saturation=1.06:gamma=1.01[graded]")
        current_v = "graded"

        # 5. Top Hook Banner Overlay (First 3.5s)
        if hook_text and self.hook_cfg.get("enabled", True):
            if self.capabilities.get("drawtext"):
                escaped_hook = self._escape_drawtext(hook_text)
                hook_dur = self.hook_cfg.get("duration_sec", 3.5)
                font_size = self.hook_cfg.get("font_size", 42)
                y_pos = self.hook_cfg.get("y_position", 140)
                font_file = self.hook_cfg.get("font_file", "")
                font_clause = f":fontfile='{font_file}'" if font_file and os.path.exists(font_file) else ""

                hook_filter = (
                    f"[{current_v}]drawtext=text='{escaped_hook}'{font_clause}:"
                    f"fontsize={font_size}:fontcolor=white:x=(w-text_w)/2:y={y_pos}:"
                    f"box=1:boxcolor=black@0.82:boxborderw=16:"
                    f"enable='between(t,0,{hook_dur})'[with_hook]"
                )
                filters.append(hook_filter)
                current_v = "with_hook"
            else:
                print("[Editor] Notice: Active FFmpeg lacks 'drawtext' filter. Skipping text banner overlay.")

        # 6. Center divider thin line (separator between top and bottom)
        filters.append(f"[{current_v}]drawbox=x=0:y={half_h - 2}:w={target_w}:h=4:color=white@0.6:t=fill[with_sep]")
        current_v = "with_sep"

        # 7. ASS Subtitles Burn-in
        if ass_path and os.path.exists(ass_path) and self.sub_cfg.get("enabled", True):
            escaped_ass = ass_path.replace("\\", "/").replace(":", r"\:")
            if self.capabilities.get("ass"):
                filters.append(f"[{current_v}]ass='{escaped_ass}'[v_out]")
                current_v = "v_out"
            elif self.capabilities.get("subtitles"):
                filters.append(f"[{current_v}]subtitles='{escaped_ass}'[v_out]")
                current_v = "v_out"
            else:
                print(f"[Editor] Notice: Active FFmpeg lacks 'libass/subtitles' filter.")
                print(f"         Subtitles file saved separately at: {ass_path}")
                print(f"         Tip: Run 'python3 scripts/download_ffmpeg_static.py' to enable caption burn-in!")
                filters.append(f"[{current_v}]null[v_out]")
                current_v = "v_out"
        else:
            filters.append(f"[{current_v}]null[v_out]")
            current_v = "v_out"

        # Audio Mix: prioritize reaction audio (1:a) at 1.0 volume and gameplay audio (0:a) at 0.5 volume
        # If one input lacks audio, handle gracefully
        audio_filter = f"[1:a]volume=1.0[a_react];[0:a]volume=0.5[a_game];[a_react][a_game]amix=inputs=2:duration=first[a_mixed];[a_mixed]loudnorm=I={lufs}:LRA=11:TP=-1.5[a_out]"

        filter_complex_str = ";".join(filters)

        ff_bin = self.ffmpeg_bin or "ffmpeg"
        cmd = [
            ff_bin, "-y",
            "-ss", str(top_start),
            "-t", str(duration),
            "-i", top_video,
            "-ss", str(bottom_start),
            "-t", str(duration),
            "-i", bottom_video,
            "-filter_complex", filter_complex_str,
            "-map", f"[{current_v}]",
            "-filter_complex", f"{filter_complex_str};{audio_filter}",
            "-map", "[a_out]",
            "-c:v", self.video_cfg.get("video_codec", "libx264"),
            "-preset", preset,
            "-crf", str(crf),
            "-r", str(fps),
            "-pix_fmt", "yuv420p",
            "-c:a", self.video_cfg.get("audio_codec", "aac"),
            "-b:a", self.video_cfg.get("audio_bitrate", "192k"),
            output_path
        ]

        # In case the audio mix fails if one video has no audio stream, provide fallback
        try:
            print(f"[Editor] Executing split-screen FFmpeg rendering for {output_path}...")
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode != 0:
                print(f"[Editor] Dual-audio mix note ({res.stderr[-150:]}). Retrying using reaction audio stream...")
                # Simplified fallback audio from bottom reaction video
                fallback_cmd = [
                    ff_bin, "-y",
                    "-ss", str(top_start), "-t", str(duration), "-i", top_video,
                    "-ss", str(bottom_start), "-t", str(duration), "-i", bottom_video,
                    "-filter_complex", filter_complex_str,
                    "-map", f"[{current_v}]",
                    "-map", "1:a?",
                    "-af", f"loudnorm=I={lufs}:LRA=11:TP=-1.5",
                    "-c:v", self.video_cfg.get("video_codec", "libx264"),
                    "-preset", preset,
                    "-crf", str(crf),
                    "-r", str(fps),
                    "-pix_fmt", "yuv420p",
                    "-c:a", self.video_cfg.get("audio_codec", "aac"),
                    "-b:a", self.video_cfg.get("audio_bitrate", "192k"),
                    output_path
                ]
                res_fb = subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res_fb.returncode != 0:
                    raise RuntimeError(f"FFmpeg split render failed:\n{res_fb.stderr}")
        except Exception as e:
            raise RuntimeError(f"FFmpeg execution error: {e}")

        return output_path
