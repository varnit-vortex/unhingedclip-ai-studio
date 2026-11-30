"""
=============================================================================
FILE: scripts/render_day2_ranking.py
WHAT THIS FILE DOES:
    This script generates Episode 2 of our viral episodic series:
    "DAY 2 - RANKING GTA 6 CRAZIEST MOMENTS 💀" (Rank #4 - The Florida Joker).
    
    Highlights:
    - Renders macOS native graphics overlay with yellow "DAY 2" banner and "#4" badge.
    - Synchronizes Speed's hilarious celebration reaction with the viral Florida Joker arrest.
    - Extracts a sharp thumbnail (`thumb.jpg`) for the Instagram grid view.
    - Automatically outputs a ready-to-copy `post_details.txt` kit.
=============================================================================
"""

import os
import subprocess


def create_day2_overlay():
    """
    Renders an ultra-sharp transparent PNG graphic overlay using macOS AppKit.
    
    Draws:
        - "DAY 2" yellow header banner
        - "RANKING GTA 6 CRAZIEST MOMENTS 💀" white title
        - "4." neon green badge on the streamer frame
    """
    overlay_path = "/tmp/day2_banner_overlay.png"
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

    var yellow = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 0.84, 0.0, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 1.0);
    var black = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.0, 0.0, 0.95);
    var green = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.95, 0.25, 1.0);

    // Top Banners
    drawOutlinedText("DAY 2", "Impact", 70, yellow, black, 5.0, 0, 1770, true);
    drawOutlinedText("RANKING GTA 6 CRAZIEST MOMENTS 💀", "Impact", 48, white, black, 4.5, 0, 1695, true);

    // Badge "4." on Speed's frame
    drawOutlinedText("4.", "Impact", 76, green, black, 5.0, 55, 990, false);

    image.unlockFocus;

    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("''' + overlay_path + '''", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path

def render_day2_reel():
    """
    Renders the complete Day 2 ranking reel with FFmpeg:
    - Crops Speed's stream and GTA 6 trailer footage
    - Chains Lanczos scaling, AMD CAS sharpening, and color grading
    - Mixes audio to -14 LUFS
    - Extracts a thumbnail image for social media preview
    - Writes the publishing metadata kit file
    """
    overlay = create_day2_overlay()
    
    speed_video = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/temp_downloads/qSyo5d-dVzA_🔴PLAYING GTA 6 EARLY ACCESS GAMEPLAY GET IN HERE!.mp4"
    gta_video = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/temp_downloads/QdBZY2fkU-0_Grand Theft Auto VI Trailer 1.mp4"
    
    out_dir = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/output/2026-11-20/day2_ranking_craziest_moments"
    os.makedirs(out_dir, exist_ok=True)
    out_mp4 = os.path.join(out_dir, "final_reel.mp4")
    
    speed_start = 196.0
    gta_start = 54.0
    duration = 22.0
    
    filter_complex = (
        "[0:v]crop=360:260:30:430,fspp=5:0,"
        "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos+accurate_rnd,crop=1080:960,"
        "cas=0.80,unsharp=5:5:1.0:5:5:0.3,eq=contrast=1.06:saturation=1.10[speed_cam];"
        "[1:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
        "eq=contrast=1.05:saturation=1.08[gta_bot];"
        "[speed_cam][gta_bot]vstack=inputs=2[stacked];"
        "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill[with_line];"
        "[2:v]scale=1080:1920:flags=lanczos[overlay_scaled];"
        "[with_line][overlay_scaled]overlay=0:0[outv];"
        "[0:a]volume=1.3[a_speed];"
        "[1:a]volume=0.6[a_gta];"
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
    
    print(f"Rendering Day 2 Ranked Reel to: {out_mp4}...")
    subprocess.run(cmd, check=True)
    print("Render finished successfully!")
    print(f"File size: {os.path.getsize(out_mp4)} bytes")
    
    # Extract crisp thumbnail for recent grid
    thumb_path = os.path.join(out_dir, "thumb.jpg")
    cmd_thumb = [
        "/opt/homebrew/bin/ffmpeg", "-y",
        "-ss", "00:00:12",
        "-i", out_mp4,
        "-vframes", "1",
        "-update", "1",
        thumb_path
    ]
    subprocess.run(cmd_thumb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Thumbnail saved to {thumb_path}")

    # Generate publishing kit
    post_txt = os.path.join(out_dir, "post_details.txt")
    with open(post_txt, "w") as f:
        f.write('''===========================================================
        INSTAGRAM REEL METADATA & PUBLISHING KIT           
===========================================================
Format: DAY 2 - RANKING GTA 6 CRAZIEST MOMENTS
Top: Speed Celebrating + Series Hook Banner + Badge 4.
Bottom: GTA 6 Florida Joker Arrest + Double Hammer Karen + Highway Crash
Audio: Speed Reaction + GTA 6 Soundscape (-14 LUFS)

-----------------------------------------------------------
1. TOP HOOK BANNER (BURNED IN):
   DAY 2
   RANKING GTA 6 CRAZIEST MOMENTS 💀
-----------------------------------------------------------

2. HIGH-CONVERSION VIRAL CAPTION (CHOOSE ONE):

[Option 1 - The Habit Loop / Series Callout] (Recommended):
Rockstar really put the real-life Florida Joker in the official trailer 💀 Moments #4 is pure insanity. Is this crazier than yesterday’s mud club or did Karen with the hammers take the crown? 

Follow @unhingedgamer.co for Day 3 🚨
Drop your wildest GTA 6 prediction below! 👇🎮

[Option 2 - Short & Punchy]:
Florida is not a real place bro 💀 Rate moment #4 from 1 to 10!

Follow @unhingedgamer.co for Day 3 🔥
.
.
-----------------------------------------------------------
3. TARGETED GLOBAL HASHTAGS:
#GTA6 #GTAVI #FloridaJoker #IShowSpeed #SpeedClips #RockstarGames #GamingMemes #UnhingedGamer #ViceCity #GTACommunity #GamingReels #TwitchClips #ViralGaming #ExplorePage

-----------------------------------------------------------
4. ENGAGEMENT STRATEGY:
- Pin a comment asking: "Should we rank the Strip Club or Jet-Ski chase for Day 3? 👇"
- Post to Story with a Poll: "Did Rockstar go too far with Florida Joker? (Yes / Best Parody Ever)"
===========================================================
''')
    print("Post details written successfully!")

if __name__ == "__main__":
    render_day2_reel()
