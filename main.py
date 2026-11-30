#!/usr/bin/env python3
"""
=============================================================================
FILE: main.py
WHAT THIS FILE DOES:
    This is the main Command-Line (CLI) command center for our automated
    video clipping pipeline!
    
    If you love using the terminal instead of a web browser, this is your
    one-stop shop to create viral vertical Reels/Shorts from any YouTube link
    or local video file.
    
    Two Powerful Modes:
    1. Single Mode (`--single`):
       Takes one video (e.g. a GTA 6 gameplay clip, podcast, or interview)
       and automatically reframes it into 9:16 vertical video with karaoke
       captions and catchy hook banners.
       
    2. Split-Screen Mode (`--split`):
       Takes TWO videos (e.g. GTA 6 gameplay on top + IShowSpeed reacting on the bottom),
       synchronizes the funniest reaction spikes, and renders a split-screen Reel!
       
    How to run (Examples for Beginners):
        python3 main.py --single "https://youtube.com/watch?v=xyz" --duration 30
        python3 main.py --split "https://youtube.com/..." "https://youtube.com/..."
=============================================================================
"""

import os
import sys
import shutil
import argparse
import datetime
from pathlib import Path
from typing import Dict, Any, Optional

import yaml
from dotenv import load_dotenv

# Automatically read environment variables (like API keys) from your .env file
load_dotenv()

# Add root directory to sys.path so imports work smoothly from anywhere
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from src.downloader import Downloader
from src.clipper import Clipper, ViralSegment
from src.editor import Editor
from src.metadata import MetadataGenerator
from src.ffmpeg_utils import get_ffmpeg_paths, check_ffmpeg_filters

# Try to use 'rich' for colorful terminal output; if not installed, fallback gracefully
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    console = Console()
except ImportError:
    console = None


def print_msg(msg: str, style: str = "white"):
    """
    Prints a nicely formatted message to the terminal.
    
    Why this helper exists:
        If the `rich` library is installed, it prints colorful bold text.
        If not, it simply prints normal text without crashing!
        
    Arguments:
        msg: The text message to display.
        style: Optional styling string (e.g. 'green', 'bold red', 'cyan').
    """
    if console:
        console.print(msg, style=style)
    else:
        print(msg)


def run_preflight_checks(config: Dict[str, Any]) -> bool:
    """
    The Pre-Flight Inspection: Checks all required tools before starting video processing!
    
    Just like an airline pilot checks the plane before takeoff, this function checks:
    1. FFmpeg & FFprobe: Are the video rendering tools installed and working?
    2. Fonts: Are Arial/Helvetica fonts available on your computer for captions?
    3. AI Keys: Did you supply a Gemini or OpenAI API key in `.env`? (If not, offline templates are used).
    
    Arguments:
        config: Configuration dictionary loaded from `config.yaml`.
        
    Returns:
        True if all critical tools are ready; False if something essential is missing.
    """
    print_msg("\n[bold cyan]=== RUNNING SYSTEM PRE-FLIGHT CHECKS ===[/bold cyan]")
    all_ok = True

    # 1. FFmpeg & FFprobe Check
    ffmpeg_bin, ffprobe_bin = get_ffmpeg_paths()

    if ffmpeg_bin:
        print_msg(f"  [green]✓[/green] FFmpeg found: [dim]{ffmpeg_bin}[/dim]")
        caps = check_ffmpeg_filters(ffmpeg_bin)
        if caps.get("ass") or caps.get("subtitles"):
            print_msg("  [green]✓[/green] Caption Burn-in Engine (libass): Ready")
        else:
            print_msg("  [yellow]![/yellow] Caption Burn-in Engine (libass): Missing from Homebrew default formula")
            print_msg("    [dim]Video will render cleanly, and subtitles.ass will be saved in output folder.[/dim]")
            print_msg("    [yellow]To burn captions directly into video:[/yellow] Run 'python3 scripts/download_ffmpeg_static.py'")
    else:
        print_msg("  [red]✗ FFmpeg missing![/red]")
        print_msg("    [yellow]Option 1 (Recommended):[/yellow] Install Homebrew first, then 'brew install ffmpeg'")
        print_msg("    [yellow]Option 2 (Direct):[/yellow] Download static FFmpeg and place it in the project's 'bin/ffmpeg'")
        all_ok = False

    # 2. Font Check
    font_path = config.get("subtitles", {}).get("font_file", "")
    if font_path and os.path.exists(font_path):
        print_msg(f"  [green]✓[/green] Caption Font found: [dim]{font_path}[/dim]")
    else:
        # Check standard macOS fallback fonts
        mac_fallbacks = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial.ttf"
        ]
        found_fallback = None
        for fb in mac_fallbacks:
            if os.path.exists(fb):
                found_fallback = fb
                break

        if found_fallback:
            print_msg(f"  [yellow]![/yellow] Configured font not found. Auto-fallback to: [dim]{found_fallback}[/dim]")
            config["subtitles"]["font_file"] = found_fallback
            config["hook_banner"]["font_file"] = found_fallback
        else:
            print_msg("  [yellow]![/yellow] No local Arial/Helvetica font file detected. FFmpeg default font engine will be used.")

    # 3. LLM API Key Check
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    if gemini_key:
        print_msg("  [green]✓[/green] Google Gemini API Key configured in .env")
    elif openai_key:
        print_msg("  [green]✓[/green] OpenAI API Key configured in .env")
    else:
        print_msg("  [yellow]![/yellow] No LLM API Key found in .env. Offline Hinglish viral templates will be used.")

    print_msg("[bold cyan]========================================[/bold cyan]\n")
    return all_ok


def save_post_details(
    output_dir: Path,
    metadata: Dict[str, Any],
    clip_info: Dict[str, Any]
):
    """
    Saves a complete, ready-to-copy social media publishing kit into `post_details.txt`.
    
    What's inside the kit:
        - The exact hook banner text burned into the video.
        - 3 engaging caption options (humorous, relatable, hot-take debate).
        - Targeted niche hashtags tailored for high reach.
        - Recommended background audio vibe and timestamp stats.
        
    Arguments:
        output_dir: Folder path where the text file will be saved.
        metadata: Dictionary generated by `MetadataGenerator` containing captions/tags.
        clip_info: Details like start second, end second, and virality score.
    """
    file_path = output_dir / "post_details.txt"
    lines = [
        "===========================================================",
        "        INSTAGRAM REEL METADATA & PUBLISHING KIT           ",
        "===========================================================",
        f"Generated At: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Clip Range: {clip_info.get('start_sec', 0)}s - {clip_info.get('end_sec', 0)}s (Duration: {clip_info.get('duration', 0)}s)",
        f"Viral Detection Score: {clip_info.get('score', 'N/A')}",
        f"Detection Logic: {clip_info.get('reason', 'N/A')}",
        "",
        "-----------------------------------------------------------",
        "1. TOP HOOK BANNER (BURNED IN FIRST 3.5s):",
        f"   {metadata.get('hook_text', '')}",
        "-----------------------------------------------------------",
        "",
        "2. VIRAL HINGLISH CAPTIONS (CHOOSE ONE):",
    ]

    for idx, cap in enumerate(metadata.get("captions", []), 1):
        lines.append(f"   [Option {idx}]:\n   {cap}\n")

    lines.extend([
        "-----------------------------------------------------------",
        "3. TARGETED NICHE HASHTAGS:",
        f"   {' '.join(metadata.get('hashtags', []))}",
        "",
        "-----------------------------------------------------------",
        "4. RECOMMENDED TRENDING AUDIO VIBE:",
        f"   🎵 {metadata.get('audio_vibe', 'Trending High-Energy Beat / Phonk')}",
        "==========================================================="
    ])

    with open(file_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print_msg(f"  [green]✓[/green] Publishing kit saved to: [dim]{file_path}[/dim]")


def main():
    """
    Main CLI entry point that coordinates argument parsing, downloading,
    clipping, subtitle generation, and video rendering.
    """
    parser = argparse.ArgumentParser(
        description="Automated 9:16 Gaming Reels Content Pipeline (GTA 6, IShowSpeed, Indian Gaming)"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--single", type=str, help="Single video URL or local file path")
    group.add_argument("--split", nargs=2, metavar=("GAMEPLAY_URL", "REACTION_URL"),
                       help="Split-screen mode: Top gameplay URL + Bottom reaction URL")

    parser.add_argument("--top-start", type=float, default=None, help="Manual start time (sec) for top/single video")
    parser.add_argument("--bottom-start", type=float, default=None, help="Manual start time (sec) for bottom reaction video")
    parser.add_argument("--section", type=str, default=None, help="Fast slice for long streams (e.g. '10:00-15:00' or '01:20:00-01:25:00')")
    parser.add_argument("--layout", type=str, choices=["streamer", "fullscreen", "blur"], default=None,
                       help="Video framing layout: 'streamer' (Top Gameplay + Bottom Facecam), 'fullscreen', or 'blur'")
    parser.add_argument("--duration", type=float, default=None, help="Reel duration in seconds (20-45s)")
    parser.add_argument("--config", type=str, default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--preview", action="store_true", help="Render a 5-second fast preview clip")
    parser.add_argument("--dry-run", action="store_true", help="Analyze and detect viral moments without rendering video")

    args = parser.parse_args()

    # Load configuration
    config_path = Path(args.config)
    if not config_path.exists():
        print_msg(f"[red]Error: Config file not found at {args.config}[/red]")
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    # Pre-flight check
    has_ffmpeg = run_preflight_checks(config)
    if not has_ffmpeg and not args.dry_run:
        print_msg("[red]Cannot proceed with video rendering without FFmpeg. Please install FFmpeg or run with --dry-run.[/red]")
        sys.exit(1)

    # Initialize modules
    downloader = Downloader(download_dir="temp_downloads")
    whisper_cfg = config.get("whisper", {})
    clipper = Clipper(
        whisper_model_size=whisper_cfg.get("model_size", "base"),
        compute_type=whisper_cfg.get("compute_type", "int8")
    )
    editor = Editor(config=config)
    metadata_gen = MetadataGenerator(config=config)

    # Destination directory
    date_str = datetime.datetime.now().strftime("%Y-%m-%d")
    output_base = Path("output") / date_str
    output_base.mkdir(parents=True, exist_ok=True)

    # Determine clip duration
    target_duration = 5.0 if args.preview else (args.duration or config.get("clip", {}).get("default_duration", 30.0))

    # ==========================================
    # MODE 1: SPLIT-SCREEN (Gameplay + Reaction)
    # ==========================================
    if args.split:
        gameplay_source, reaction_source = args.split
        print_msg(f"\n[bold magenta]🚀 LAUNCHING SPLIT-SCREEN REEL PIPELINE[/bold magenta]")
        print_msg(f"  Top Gameplay Source:   {gameplay_source}")
        print_msg(f"  Bottom Reaction Source: {reaction_source}\n")

        # Step 1: Download / Locate source files
        print_msg("[cyan]Step 1/5: Downloading & Extracting Source Media...[/cyan]")
        top_file, top_info = downloader.download(gameplay_source, section=args.section)
        bottom_file, bottom_info = downloader.download(reaction_source)

        top_title = top_info.get("title", "GTA_Gameplay")
        bottom_title = bottom_info.get("title", "Gamer_Reaction")

        # Step 2: Extract audio for analysis
        print_msg("\n[cyan]Step 2/5: Extracting Audio for Speech & Loudness Analysis...[/cyan]")
        react_audio = downloader.extract_audio(bottom_file)
        react_heatmap = downloader.extract_heatmap(bottom_info)

        # Step 3: Viral Moment Detection
        print_msg("\n[cyan]Step 3/5: Detecting High-Energy Reaction Moments...[/cyan]")
        if args.bottom_start is not None:
            # User specified manual start
            b_start = args.bottom_start
            b_end = b_start + target_duration
            segments = [ViralSegment(
                start_time=b_start,
                end_time=b_end,
                score=1.0,
                reason="Manual timestamp override",
                transcript=f"Manual segment from {b_start}s to {b_end}s",
                words=[]
            )]
        else:
            segments = clipper.find_viral_segments(
                audio_wav=react_audio,
                heatmap_data=react_heatmap,
                target_duration=target_duration,
                top_k=config.get("clip", {}).get("top_n_clips", 3),
                total_duration=bottom_info.get("duration")
            )

        print_msg(f"\n[green]✓ Found {len(segments)} candidate viral reaction segment(s):[/green]")
        for i, seg in enumerate(segments, 1):
            print_msg(f"   [bold]Clip {i}:[/bold] {seg.start_time}s - {seg.end_time}s | Score: {seg.score} | Reason: {seg.reason}")

        # Process clips
        top_start_base = args.top_start if args.top_start is not None else 10.0

        for idx, seg in enumerate(segments, 1):
            clip_name = f"split_reel_{idx}_{downloader.sanitize_filename(bottom_title)}"
            clip_dir = output_base / clip_name
            clip_dir.mkdir(parents=True, exist_ok=True)

            print_msg(f"\n[bold yellow]--- Processing Reel {idx}/{len(segments)}: {clip_name} ---[/bold yellow]")

            # Step 4: Generate Hinglish Viral Metadata
            print_msg("[cyan]Step 4/5: Generating Hinglish Hook & Instagram Captions via LLM...[/cyan]")
            context_title = f"GTA 6 Gameplay + {bottom_title}"
            meta = metadata_gen.generate(
                video_title=context_title,
                transcript_snippet=seg.transcript or bottom_title,
                is_split_screen=True
            )
            print_msg(f"  [bold]Hinglish Hook Banner:[/bold] {meta.get('hook_text')}")

            # Generate Subtitle File (.ass)
            ass_path = str(clip_dir / "subtitles.ass")
            editor.generate_ass_subtitles(
                words=seg.words,
                start_offset=seg.start_time,
                duration=target_duration,
                output_ass_path=ass_path
            )

            # Step 5: Render Video
            final_video_path = str(clip_dir / "final_reel.mp4")

            if args.dry_run:
                print_msg("[yellow][DRY RUN] Skipping FFmpeg render step.[/yellow]")
            else:
                print_msg("[cyan]Step 5/5: Rendering 1080x1920 Split-Screen with FFmpeg Engine...[/cyan]")
                editor.render_split_screen(
                    top_video=top_file,
                    top_start=top_start_base,
                    bottom_video=bottom_file,
                    bottom_start=seg.start_time,
                    duration=target_duration,
                    output_path=final_video_path,
                    hook_text=meta.get("hook_text", ""),
                    ass_path=ass_path
                )
                print_msg(f"[bold green]✓ Reel #{idx} rendered successfully: {final_video_path}[/bold green]")

            # Save post_details.txt
            save_post_details(
                output_dir=clip_dir,
                metadata=meta,
                clip_info={
                    "start_sec": seg.start_time,
                    "end_sec": seg.end_time,
                    "duration": target_duration,
                    "score": seg.score,
                    "reason": seg.reason
                }
            )

    # ==========================================
    # MODE 2: SINGLE VIDEO (Auto-crop to 9:16)
    # ==========================================
    else:
        single_source = args.single
        print_msg(f"\n[bold magenta]🚀 LAUNCHING SINGLE VIDEO REEL PIPELINE[/bold magenta]")
        print_msg(f"  Source: {single_source}\n")

        # Step 1: Download / Locate
        print_msg("[cyan]Step 1/5: Downloading Media...[/cyan]")
        video_file, info = downloader.download(single_source, section=args.section)
        video_title = info.get("title", "Gameplay_Clip")

        # Step 2: Audio extraction
        print_msg("\n[cyan]Step 2/5: Extracting Audio for Speech & Loudness Analysis...[/cyan]")
        audio_file = downloader.extract_audio(video_file)
        heatmap_data = downloader.extract_heatmap(info)

        # Step 3: Viral Detection
        print_msg("\n[cyan]Step 3/5: Detecting High-Energy Segments...[/cyan]")
        if args.top_start is not None:
            s_start = args.top_start
            s_end = s_start + target_duration
            segments = [ViralSegment(
                start_time=s_start,
                end_time=s_end,
                score=1.0,
                reason="Manual timestamp override",
                transcript=f"Manual segment from {s_start}s to {s_end}s",
                words=[]
            )]
        else:
            segments = clipper.find_viral_segments(
                audio_wav=audio_file,
                heatmap_data=heatmap_data,
                target_duration=target_duration,
                top_k=config.get("clip", {}).get("top_n_clips", 3),
                total_duration=info.get("duration")
            )

        # Process clips
        for idx, seg in enumerate(segments, 1):
            clip_name = f"single_reel_{idx}_{downloader.sanitize_filename(video_title)}"
            clip_dir = output_base / clip_name
            clip_dir.mkdir(parents=True, exist_ok=True)

            print_msg(f"\n[bold yellow]--- Processing Reel {idx}/{len(segments)}: {clip_name} ---[/bold yellow]")

            # Step 4: Metadata
            print_msg("[cyan]Step 4/5: Generating Hinglish Hook & Captions via LLM...[/cyan]")
            meta = metadata_gen.generate(
                video_title=video_title,
                transcript_snippet=seg.transcript or video_title,
                is_split_screen=False
            )
            print_msg(f"  [bold]Hinglish Hook Banner:[/bold] {meta.get('hook_text')}")

            # Subtitles
            ass_path = str(clip_dir / "subtitles.ass")
            editor.generate_ass_subtitles(
                words=seg.words,
                start_offset=seg.start_time,
                duration=target_duration,
                output_ass_path=ass_path
            )

            # Step 5: Render
            final_video_path = str(clip_dir / "final_reel.mp4")

            if args.dry_run:
                print_msg("[yellow][DRY RUN] Skipping FFmpeg render step.[/yellow]")
            else:
                print_msg("[cyan]Step 5/5: Rendering 1080x1920 Blurred-BG Reel with FFmpeg Engine...[/cyan]")
                editor.render_single_reel(
                    input_video=video_file,
                    start_time=seg.start_time,
                    duration=target_duration,
                    output_path=final_video_path,
                    hook_text=meta.get("hook_text", ""),
                    ass_path=ass_path,
                    layout_mode=args.layout
                )
                print_msg(f"[bold green]✓ Reel #{idx} rendered successfully: {final_video_path}[/bold green]")

            # Save post_details.txt
            save_post_details(
                output_dir=clip_dir,
                metadata=meta,
                clip_info={
                    "start_sec": seg.start_time,
                    "end_sec": seg.end_time,
                    "duration": target_duration,
                    "score": seg.score,
                    "reason": seg.reason
                }
            )

    print_msg("\n[bold green]🎉 ALL REELS COMPLETED SUCCESSFULLY![/bold green]")
    print_msg(f"[bold cyan]Inspect your outputs in:[/bold cyan] {output_base.resolve()}\n")


if __name__ == "__main__":
    main()
