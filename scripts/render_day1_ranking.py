"""
=============================================================================
FILE: scripts/render_day1_ranking.py
WHAT THIS FILE DOES:
    This script generates a specialized episodic series Reel:
    "DAY 1 - RANKING GTA 6 CRAZIEST MOMENTS 💀" (Rank #5).
    
    Why series content is viral:
        Social media algorithms LOVE episodic series ("Day 1 of 30", "Part 1 of 5")
        because viewers follow the account just to see the next episode!
        
    How it works:
        1. It uses macOS native Apple Cocoa (JXA / AppKit) to draw ultra-crisp,
           vector-rendered text overlays (Impact font with bold outline).
        2. Top Half: Streamer (IShowSpeed) facecam with AMD FidelityFX CAS sharpening.
        3. Bottom Half: GTA 6 Gameplay footage.
        4. Audio: High-energy dual audio mix mastered to -14 LUFS.
=============================================================================
"""

import os
import subprocess


def create_overlay():
    """
    Renders an ultra-sharp, anti-aliased 1080x1920 PNG graphics overlay using macOS AppKit.
    
    Why use macOS AppKit / JXA instead of PIL (Pillow)?
        macOS native typography has gorgeous sub-pixel text rendering with authentic
        drop shadows and stroke outlines, creating a professional broadcast look
        similar to Netflix or ESPN graphics!
        
    Returns:
        Path to the generated transparent PNG overlay file.
    """
    overlay_path = "/tmp/day1_banner_overlay.png"
    jxa_script = '''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    function drawOutlinedText(text, fontName, fontSize, fillColor, strokeColor, strokeWidth, x, y, isCentered) {
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(fillColor, $.NSForegroundColorAttributeName);
        dict.setObjectForKey(strokeColor, $.NSStrokeColorAttributeName);
        dict.setObjectForKey($.NSNumber.numberWithFloat(-Math.abs(strokeWidth)), $.NSStrokeWidthAttributeName);
        
        var textSize = str.sizeWithAttributes(dict);
        var drawX = isCentered ? (1080 - textSize.width) / 2 : x;
        var drawY = y;
        
        str.drawAtPointWithAttributes($.NSMakePoint(drawX, drawY), dict);
    }

    var yellow = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 0.82, 0.0, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 1.0);
    var black = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.0, 0.0, 0.95);
    var green = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.95, 0.25, 1.0);

    // Top Banners
    drawOutlinedText("DAY 1", "Impact", 68, yellow, black, 5.0, 0, 1770, true);
    drawOutlinedText("RANKING GTA 6 CRAZIEST MOMENTS 💀", "Impact", 48, white, black, 4.5, 0, 1695, true);

    // Badge "5." on Speed's frame
    drawOutlinedText("5.", "Impact", 74, green, black, 5.0, 55, 990, false);

    image.unlockFocus;

    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("''' + overlay_path + '''", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path


def render_day1_reel():
    """
    Renders the complete Day 1 ranking reel with FFmpeg:
    - Slices Speed's stream and GTA 6 trailer
    - Applies CAS sharpening, unsharp mask, and color-grading
    - Overlays the Day 1 graphic banners
    - Normalizes audio to -14 LUFS
    """
    overlay = create_overlay()
    
    speed_video = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/temp_downloads/qSyo5d-dVzA_🔴PLAYING GTA 6 EARLY ACCESS GAMEPLAY GET IN HERE!.mp4"
    gta_video = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/temp_downloads/QdBZY2fkU-0_Grand Theft Auto VI Trailer 1.mp4"
    
    out_dir = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/output/2026-11-20/day1_ranking_craziest_moments"
    os.makedirs(out_dir, exist_ok=True)
    out_mp4 = os.path.join(out_dir, "final_reel.mp4")
    
    speed_start = 12.0
    gta_start = 45.0
    duration = 30.0
    
    filter_complex = (
        "[0:v]crop=340:210:35:465,fspp=5:0,"
        "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos+accurate_rnd,crop=1080:960,"
        "cas=0.80,unsharp=5:5:1.0:5:5:0.3,eq=contrast=1.06:saturation=1.10[speed_cam];"
        "[1:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
        "eq=contrast=1.05:saturation=1.08[gta_bot];"
        "[speed_cam][gta_bot]vstack=inputs=2[stacked];"
        "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill[with_line];"
        "[2:v]scale=1080:1920:flags=lanczos[overlay_scaled];"
        "[with_line][overlay_scaled]overlay=0:0[outv];"
        "[0:a]volume=1.3[a_speed];"
        "[1:a]volume=0.5[a_gta];"
        "[a_speed][a_gta]amix=inputs=2:duration=first:dropout_transition=2[a_mix];"
        "[a_mix]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
    )
    
    cmd = [
        "/opt/homebrew/bin/ffmpeg", "-y",
        "-ss", str(speed_start), "-t", str(duration), "-i", speed_video,
        "-ss", str(gta_start), "-t", str(duration), "-i", gta_video,
        "-i", overlay,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "[a_out]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-r", "30",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        out_mp4
    ]
    
    print(f"Rendering Day 1 Ranked Reel to: {out_mp4}...")
    subprocess.run(cmd, check=True)
    print("Render finished successfully!")
    print(f"File size: {os.path.getsize(out_mp4)} bytes")

if __name__ == "__main__":
    render_day1_reel()
