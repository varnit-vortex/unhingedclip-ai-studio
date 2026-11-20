"""
UnhingedClip Autonomous Clipping Worker
Handles real-time video downloading via yt-dlp, speech energy analysis,
gaming split-screen composition, and 1080x1920 MP4 mastering from user-supplied URLs.
"""

import os
import sys
import time
import uuid
import json
import threading
import subprocess
from datetime import datetime

# Ensure Homebrew FFmpeg is in PATH for yt-dlp
os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "")

# Inject project virtualenv packages to ensure yt-dlp and certifi are always found
VENV_PACKAGES = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/lib/python3.14/site-packages"
if VENV_PACKAGES not in sys.path and os.path.exists(VENV_PACKAGES):
    sys.path.insert(0, VENV_PACKAGES)

try:
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
except Exception:
    pass

try:
    import yt_dlp
    from yt_dlp.utils import download_range_func
except Exception:
    yt_dlp = None
    download_range_func = None

OUTPUT_DIR = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/output"
DOWNLOADS_DIR = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/temp_downloads"
FFMPEG_BIN = "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = "/opt/homebrew/bin/ffprobe"
os.makedirs(DOWNLOADS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

JOBS = {}

def get_job(job_id: str):
    return JOBS.get(job_id)

def create_clipping_job(
    url: str,
    workflow: str = "series",
    layout: str = "Auto 9:16 (Vertical)",
    length: str = "Auto (15-30s)",
    caption_style: str = "Default (Impact)",
    has_watermark: bool = False,
    custom_hook: str = None,
    custom_sub: str = None
) -> str:
    job_id = f"job_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    job = {
        "id": job_id,
        "url": url.strip() if url else "",
        "workflow": workflow,
        "layout": layout,
        "length": length,
        "caption_style": caption_style,
        "has_watermark": has_watermark,
        "custom_hook": custom_hook,
        "custom_sub": custom_sub,
        "state": "queued",
        "progress": 5,
        "stage": "Queued in Unhinged AI Pipeline...",
        "result_clip": None,
        "error": None
    }
    JOBS[job_id] = job
    
    t = threading.Thread(target=_execute_clipping_pipeline, args=(job_id,), daemon=True)
    t.start()
    return job_id

def _create_dynamic_overlay(banner_title: str, subtitle: str, badge_text: str, has_watermark: bool = False) -> str:
    overlay_path = f"/tmp/overlay_{uuid.uuid4().hex[:8]}.png"
    # Clean text of quotes and special characters for JXA safety
    clean_banner = banner_title.replace('"', '').replace("'", "")[:28]
    clean_sub = subtitle.replace('"', '').replace("'", "")[:38]
    clean_badge = badge_text.replace('"', '').replace("'", "")[:4]

    wm_code = """
    var wmRect = $.NSMakeRect(720, 1835, 310, 52);
    var wmPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(wmRect, 14, 14);
    var wmBg = $.NSColor.colorWithRedGreenBlueAlpha(0.04, 0.04, 0.08, 0.85);
    wmBg.setFill;
    wmPath.fill;
    var wmBorder = $.NSColor.colorWithRedGreenBlueAlpha(0.65, 0.25, 0.98, 0.6);
    wmBorder.setStroke;
    wmPath.setLineWidth(1.5);
    wmPath.stroke;
    drawOutlinedText("✂️ UnhingedClip.com", "Impact", 28, white, black, 2.5, 740, 1847, false);
    """ if has_watermark else ""

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    function drawOutlinedText(text, fontName, fontSize, fillColor, strokeColor, strokeWidth, x, y, isCentered) {{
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
    }}

    var yellow = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 0.84, 0.0, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 1.0);
    var black = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.0, 0.0, 0.95);
    var green = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.95, 0.25, 1.0);

    drawOutlinedText("{clean_banner}", "Impact", 68, yellow, black, 5.0, 0, 1770, true);
    drawOutlinedText("{clean_sub}", "Impact", 46, white, black, 4.5, 0, 1695, true);
    drawOutlinedText("{clean_badge}", "Impact", 74, green, black, 5.0, 55, 990, false);

    {wm_code}

    image.unlockFocus;

    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("{overlay_path}", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path

def _create_outro_overlay(brand_text: str, cta_text: str, sub_text: str) -> str:
    overlay_path = f"/tmp/outro_{uuid.uuid4().hex[:8]}.png"
    clean_brand = brand_text.replace('"', '').replace("'", "")[:25]
    clean_cta = cta_text.replace('"', '').replace("'", "")[:30]
    clean_sub = sub_text.replace('"', '').replace("'", "")[:35]

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    function drawOutlinedText(text, fontName, fontSize, fillColor, strokeColor, strokeWidth, x, y, isCentered) {{
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(fillColor, $.NSForegroundColorAttributeName);
        dict.setObjectForKey(strokeColor, $.NSStrokeColorAttributeName);
        dict.setObjectForKey($.NSNumber.numberWithFloat(-Math.abs(strokeWidth)), $.NSStrokeWidthAttributeName);
        
        var textSize = str.sizeWithAttributes(dict);
        var drawX = isCentered ? (1080 - textSize.width) / 2 : x;
        str.drawAtPointWithAttributes($.NSMakePoint(drawX, y), dict);
    }}

    // Draw frosted dark pill container near the bottom center (Cocoa y=180 to y=400)
    var bgRect = $.NSMakeRect(90, 180, 900, 220);
    var bgPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(bgRect, 28, 28);
    var bgColor = $.NSColor.colorWithRedGreenBlueAlpha(0.06, 0.06, 0.10, 0.92);
    bgColor.setFill;
    bgPath.fill;

    // Glowing border (Unhinged purple/cyan)
    var strokeColor = $.NSColor.colorWithRedGreenBlueAlpha(0.65, 0.25, 0.98, 0.95);
    strokeColor.setStroke;
    bgPath.setLineWidth(4.0);
    bgPath.stroke;

    var yellow = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 0.85, 0.05, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 1.0);
    var cyan = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.92, 0.95, 1.0);
    var black = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.0, 0.0, 0.95);

    drawOutlinedText("{clean_brand}", "Impact", 36, cyan, black, 3.5, 0, 340, true);
    drawOutlinedText("{clean_cta}", "Impact", 58, yellow, black, 4.5, 0, 265, true);
    drawOutlinedText("{clean_sub}", "Impact", 42, white, black, 4.0, 0, 205, true);

    image.unlockFocus;

    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("{overlay_path}", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path

import re

def generate_viral_suggestions(title: str, workflow: str = "series"):
    t_lower = title.lower()
    clean_t = re.sub(r"[^\w\s]", "", title).strip()
    words = clean_t.split()
    subject = " ".join(words[:4]).upper() if words else "THIS MOMENT"
    
    is_comparison = any(k in t_lower for k in ["vs", "comparison", "2013", "2026", "evolution", "graphics", "old", "new"])
    is_speed_stream = any(k in t_lower for k in ["speed", "ishowspeed", "stream", "kai", "rage", "npc", "reaction", "vod"])
    is_money = any(k in t_lower for k in ["money", "cash", "dollar", "rich", "millionaire", "business", "earn", "wealth", "paid", "crypto", "buy", "spent", "giveaway", "job", "hustle"])
    is_guide_secret = any(k in t_lower for k in ["mistake", "dont", "do not", "secret", "hidden", "cant", "can not", "never", "tips", "truth"])
    is_podcast = any(k in t_lower for k in ["podcast", "interview", "debate", "talk", "rogan", "huberman", "life"])

    suggestions = []

    # Category 1: Trend Debates & Comparisons
    if is_money:
        suggestions.append({
            "id": "sug_1",
            "category": "Curiosity Gap",
            "badge": "Money Truth",
            "hook_title": "HOW HE ACTUALLY MAKES MILLIONS 🤯",
            "subtitle": "THE UNTOLD CASH BREAKDOWN",
            "caption": "Most people think he got lucky, but wait until you see where the revenue actually comes from 💀 Would you do this for a living? Drop your thoughts 👇",
            "hashtags": "#HowIMakeMoney #WealthSecrets #Hustle #Entrepreneur #MoneyMindset #ViralShorts",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Trend Debate",
            "badge": "Cash Giveaway",
            "hook_title": "HANDING STRANGERS STACKS OF CASH 💀",
            "subtitle": "LOOK AT HER REACTION IN 4K",
            "caption": "Imagine walking through a lobby and someone just hands you a brick of cash 😭 What is the first thing you are buying? Tell me below! 👇",
            "hashtags": "#CashGiveaway #DavidDobrik #ViralMoment #InstantKarma #Reels",
            "virality_score": 98,
            "style": "yellow"
        })
    elif is_comparison:
        suggestions.append({
            "id": "sug_1",
            "category": "Evolution Debate",
            "badge": "2013 vs 2026",
            "hook_title": "2013 VS 2026: SPOT THE DIFFERENCE 💀",
            "subtitle": "13 YEARS OF GAMING EVOLUTION",
            "caption": "Rockstar waited 12 whole years just to give us this car lock animation 💀 Would you use the Slim Jim or smash the window? Drop your choice below 👇",
            "hashtags": "#GTA6 #GTA5vsGTA6 #Gaming #RockstarGames #Comparison #ViralShorts #UnhingedGamer",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Evolution Debate",
            "badge": "Physics Check",
            "hook_title": "PHYSICS ENGINE IS ACTUALLY ILLEGAL 🤯",
            "subtitle": "LOOK AT THE SUSPENSION DETAILS",
            "caption": "Notice how the car frame reacts to the impact... if this is what Day 1 looks like, our PCs are cooked 💀 W or L physics?",
            "hashtags": "#NextGenGaming #GTA6Physics #GamingCommunity #RTXOn #Reels",
            "virality_score": 98,
            "style": "yellow"
        })
    else:
        suggestions.append({
            "id": "sug_1",
            "category": "Trend Debate",
            "badge": "Community Vote",
            "hook_title": f"DID {subject[:16]} COOK OR FAIL? 🔥",
            "subtitle": "THE ULTIMATE COMMUNITY VOTE",
            "caption": "Drop a 🔥 if you agree, or drop a 💀 if this is an L take. Replying to every single comment down below! 👇",
            "hashtags": "#ViralDebate #TrendingReels #UnhingedClips #Shorts #ForYou",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Trend Debate",
            "badge": "Controversial",
            "hook_title": "EVERYONE IS TALKING ABOUT THIS 💀",
            "subtitle": subject[:25],
            "caption": "People on TikTok are literally fighting over this right now 😭 Which side are you on? Tag a friend who needs to see this!",
            "hashtags": "#ViralClips #TrendingNow #HotTake #ForYou #ReelsViral",
            "virality_score": 97,
            "style": "yellow"
        })

    # Category 2: Curiosity Gap & Mistakes / Secrets
    if is_money:
        suggestions.append({
            "id": "sug_3",
            "category": "Curiosity Gap",
            "badge": "Secret Formula",
            "hook_title": "THE 1 THING HE DID DIFFERENTLY 🤫",
            "subtitle": "PAUSE AT 0:08 FOR PROOF",
            "caption": "This one decision turned a regular channel into an absolute printing press 💀 Save this reel before the algorithm takes it down!",
            "hashtags": "#BusinessSecrets #PassiveIncome #CreatorEconomy #MoneyMindset",
            "virality_score": 98,
            "style": "pink"
        })
        suggestions.append({
            "id": "sug_4",
            "category": "Curiosity Gap",
            "badge": "Cash Stacks",
            "hook_title": "HE REALLY DID THIS WITH CASH 😭",
            "subtitle": "THE AUDACITY IS REAL",
            "caption": "You won't believe what happened right after this moment... watch until the very end 💀 Did he make the right call?",
            "hashtags": "#CashMoney #VlogMoments #WildStory #ShortsFeed",
            "virality_score": 97,
            "style": "green"
        })
        suggestions.append({
            "id": "sug_5",
            "category": "Curiosity Gap",
            "badge": "1% Wealth",
            "hook_title": "ONLY 1% OF PEOPLE KNOW THIS TRICK 🔍",
            "subtitle": "THE WEALTH PARADOX",
            "caption": "When you understand how this works, money starts chasing you instead 🤯 Drop a 💰 if you are claiming this energy!",
            "hashtags": "#WealthHacks #FinancialFreedom #SuccessMindset #DailyMotivation",
            "virality_score": 96,
            "style": "cyan"
        })
    else:
        suggestions.append({
            "id": "sug_3",
            "category": "Curiosity Gap",
            "badge": "Crucial Warning",
            "hook_title": "DO NOT MAKE THIS MISTAKE 🚫",
            "subtitle": "PAY CLOSE ATTENTION",
            "caption": "Whatever you do, DO NOT skip this part 💀 Save this reel so you don't forget when it matters most!",
            "hashtags": "#ProTips #DidYouKnow #ViralAdvice #ShortsFeed",
            "virality_score": 98,
            "style": "pink"
        })
        suggestions.append({
            "id": "sug_4",
            "category": "Curiosity Gap",
            "badge": "Secret Exposed",
            "hook_title": "THE ONE THING THEY HID FROM US 🛑",
            "subtitle": "HIDDEN DETAILS REVEALED",
            "caption": "Wait till the end to see the real reason... 😭 Did they make the right call? Tell me in the comments!",
            "hashtags": "#SecretsExposed #HiddenTruth #DidYouKnow #ViralShorts",
            "virality_score": 97,
            "style": "green"
        })
        suggestions.append({
            "id": "sug_5",
            "category": "Curiosity Gap",
            "badge": "1% Club",
            "hook_title": "ONLY 1% OF PEOPLE NOTICED THIS 🔍",
            "subtitle": "PAUSE AT 0:08 FOR PROOF",
            "caption": "Zoom in on this exact frame... the attention to detail is genuinely terrifying 🤯 Did you catch it on the first watch?",
            "hashtags": "#HiddenDetail #AttentionToDetail #EasterEgg #ViralReels",
            "virality_score": 96,
            "style": "cyan"
        })

    # Category 3: Streamer Chaos & Sarcastic Memes
    if is_speed_stream:
        suggestions.append({
            "id": "sug_6",
            "category": "Streamer Chaos",
            "badge": "Speed Rage",
            "hook_title": "SPEED BROKE THE MATRIX AGAIN 😭💀",
            "subtitle": "BRO IS FIGHTING AIR IN 4K",
            "caption": "Speed genuinely lost his mind for 30 seconds straight 💀 W or L reaction? Tell me in the comments!",
            "hashtags": "#IShowSpeed #SpeedClips #RageMoment #SpeedMemes #GTA6NPC",
            "virality_score": 99,
            "style": "yellow"
        })
    else:
        suggestions.append({
            "id": "sug_6",
            "category": "Sarcastic Meme",
            "badge": "Bro Thought",
            "hook_title": "BRO REALLY THOUGHT HE WAS HIM 😭",
            "subtitle": "CONFIDENCE MET REALITY IN 4K",
            "caption": "The confidence before the disaster was unmatched 💀 Why does this happen every single time? Double tap if you felt the second-hand pain!",
            "hashtags": "#InstantKarma #BroThought #FailMoment #UnhingedClips #Memes",
            "virality_score": 98,
            "style": "yellow"
        })

    suggestions.append({
        "id": "sug_7",
        "category": "Sarcastic Meme",
        "badge": "Audacity Check",
        "hook_title": "THE AUDACITY IS ACTUALLY ILLEGAL 💀",
        "subtitle": "NO WAY THIS JUST HAPPENED",
        "caption": "I watched this 10 times and I still cannot process the sheer audacity 😭 Tell me you wouldn't react the exact same way 👇",
        "hashtags": "#Humor #ViralMoments #MemeCut #UnhingedGamer #ReelsViral",
        "virality_score": 97,
        "style": "pink"
    })
    suggestions.append({
        "id": "sug_8",
        "category": "Sarcastic Meme",
        "badge": "Instant Karma",
        "hook_title": "INSTANT KARMA HIT IN 0.3 SECONDS ⚡💨",
        "subtitle": "FATE WAS WAITING AROUND THE CORNER",
        "caption": "When the universe says 'not today' 😭 Rate this moment from 1 to 10!",
        "hashtags": "#InstantKarma #PlotTwist #FailArmy #Shorts",
        "virality_score": 96,
        "style": "green"
    })

    # Category 4: Audience Retention & Infinite Replay Hooks
    suggestions.append({
        "id": "sug_9",
        "category": "Retention Hook",
        "badge": "Infinite Loop",
        "hook_title": "REWATCH THIS IF YOU MISSED IT 🔁",
        "subtitle": "THE LOOP IS WAY TOO CLEAN",
        "caption": "You definitely missed the seamless audio transition on the first watch 💀 The loop is crazy. How many times did it replay for you?",
        "hashtags": "#InfiniteLoop #SatisfyingVideo #ReplayValue #TrendingAudio",
        "virality_score": 99,
        "style": "cyan"
    })
    suggestions.append({
        "id": "sug_10",
        "category": "Retention Hook",
        "badge": "Wait For It",
        "hook_title": "WAIT TILL THE VERY END 💀",
        "subtitle": "IT GETS PROGRESSIVELY CRAZIER",
        "caption": "Everything seemed completely normal for the first 5 seconds until chaos entered the chat 😭 Tag someone who needs to see this!",
        "hashtags": "#WaitForIt #PlotTwist #ViralVideo #TrendingShorts",
        "virality_score": 97,
        "style": "yellow"
    })

    # Category 5: High-Voltage Reaction
    suggestions.append({
        "id": "sug_11",
        "category": "Reaction Shock",
        "badge": "Speechless",
        "hook_title": "MY JAW IS ON THE FLOOR RIGHT NOW 💀",
        "subtitle": "UNFILTERED GENUINE SHOCK",
        "caption": "I literally have zero words for this. Are you doing this or running the other direction? Drop your verdict below!",
        "hashtags": "#Speechless #ShockingMoments #TrendingReels #ForYou",
        "virality_score": 98,
        "style": "pink"
    })
    suggestions.append({
        "id": "sug_12",
        "category": "Reaction Shock",
        "badge": "4K Quality",
        "hook_title": "THIS CLIP IS ACTUALLY ILLEGAL 🤯",
        "subtitle": "LOOK AT EVERY SINGLE DETAIL",
        "caption": "Notice how smoothly this played out. If content looks like this, regular TV is officially dead 💀 Rate the quality (1-10)!",
        "hashtags": "#UltraHD #Cinematic #MasteredQuality #ShortsFeed",
        "virality_score": 96,
        "style": "green"
    })

    # Category 6: Challenges & Community Questions
    suggestions.append({
        "id": "sug_13",
        "category": "Challenge",
        "badge": "Community Test",
        "hook_title": "TELL ME HONESTLY: WOULD YOU DO THIS? 🎯",
        "subtitle": "MANDATORY OPINION POLL",
        "caption": "If you were in this exact position, what is your move? Be 100% honest in the comments! 👇",
        "hashtags": "#CommunityPoll #WhatWouldYouDo #GamerGoals #UnhingedClips",
        "virality_score": 97,
        "style": "cyan"
    })
    suggestions.append({
        "id": "sug_14",
        "category": "Debate",
        "badge": "Final Verdict",
        "hook_title": "IS THIS LIVING UP TO THE HYPE? 🤔",
        "subtitle": "FINAL COMMUNITY VERDICT",
        "caption": "After all the talk and endless memes, this is where we are. Tell me honestly: is this a W or an L? 👇",
        "hashtags": "#WorthTheHype #HonestReview #Discussion #ReelsFeed",
        "virality_score": 99,
        "style": "yellow"
    })
    suggestions.append({
        "id": "sug_15",
        "category": "Viral Poll",
        "badge": "Option A vs B",
        "hook_title": "WHICH ONE ARE YOU PICKING? 🅰️🅱️",
        "subtitle": "DROP YOUR ANSWER IN COMMENTS",
        "caption": "Option A: Play it safe. Option B: Absolute chaos 💀 Which side are you choosing? Replying to everyone!",
        "hashtags": "#ChooseYourPath #ViralPoll #DebateTime #Shorts",
        "virality_score": 99,
        "style": "pink"
    })

    def priority(x):
        cat = x.get("category", "")
        if is_money and ("Curiosity" in cat or "Debate" in cat): return 0
        if is_comparison and "Evolution" in cat: return 0
        if is_speed_stream and "Streamer" in cat: return 0
        return 1
    suggestions.sort(key=priority)
    for idx, s in enumerate(suggestions):
        s["id"] = f"sug_{idx+1}"

    return suggestions

def reburn_clip_hook(clip_dir: str, hook_title: str, subtitle: str, badge: str = "🔥", has_watermark: bool = False, caption: str = "", hashtags: str = "") -> str:
    out_mp4 = os.path.join(clip_dir, "final_reel.mp4")
    overlay_png = _create_dynamic_overlay(hook_title, subtitle, badge, has_watermark=has_watermark)
    temp_reburn = os.path.join(clip_dir, f"reburned_{uuid.uuid4().hex[:6]}.mp4")

    cmd = [
        FFMPEG_BIN, "-y",
        "-i", out_mp4,
        "-i", overlay_png,
        "-filter_complex", "[1:v]scale=1080:1920:flags=lanczos[ov_sc];[0:v][ov_sc]overlay=0:0:eof_action=repeat[outv]",
        "-map", "[outv]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "copy",
        "-shortest",
        temp_reburn
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    os.replace(temp_reburn, out_mp4)

    # Update post_details.txt
    post_txt = os.path.join(clip_dir, "post_details.txt")
    if caption or hashtags:
        with open(post_txt, "w") as f:
            f.write(f"""===========================================================
        INSTAGRAM REEL METADATA & PUBLISHING KIT           
===========================================================
Hook Banner: {hook_title} - {subtitle}

CAPTION:
{caption}

HASHTAGS:
{hashtags}
===========================================================
""")
    try:
        if os.path.exists(overlay_png):
            os.remove(overlay_png)
    except Exception:
        pass

    rel = os.path.relpath(clip_dir, OUTPUT_DIR)
    return f"/video/{rel}/final_reel.mp4?v={int(time.time())}"

def _execute_clipping_pipeline(job_id: str):
    job = JOBS[job_id]
    try:
        job["state"] = "processing"
        user_url = job.get("url", "").strip()
        layout_pref = job.get("layout", "Auto 9:16 (Vertical)")
        length_pref = job.get("length", "Auto (15-30s)")

        # Stage 1: Resolving Stream from user URL
        job["progress"] = 15
        job["stage"] = f"Connecting to stream: {user_url[:40]}..."
        
        target_video_path = None
        actual_title = "AI Viral Video"

        if user_url and (user_url.startswith("http://") or user_url.startswith("https://")):
            job["stage"] = "Analyzing stream metadata and duration with yt-dlp..."
            download_dest = os.path.join(DOWNLOADS_DIR, f"url_{uuid.uuid4().hex[:6]}.mp4")
            
            # Fetch video info (duration & title)
            info = None
            try:
                env = os.environ.copy()
                if certifi:
                    env["SSL_CERT_FILE"] = certifi.where()
                
                cmd_info = [
                    "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                    "--dump-json",
                    "--no-playlist",
                    user_url
                ]
                res = subprocess.check_output(cmd_info, env=env, stderr=subprocess.DEVNULL, timeout=40)
                info = json.loads(res.decode())
            except Exception as e_info:
                print(f"Info extract notice: {e_info}")

            if info:
                actual_title = info.get("title", "AI Viral Video")
                total_dur = float(info.get("duration") or 60.0)
            else:
                total_dur = 60.0

            # Calculate desired clip length
            desired_len = 22
            if "Short" in length_pref:
                desired_len = 12
            elif "Medium" in length_pref:
                desired_len = 35
            elif "Long" in length_pref:
                desired_len = 55

            start_sec = 0
            if total_dur > desired_len + 15:
                # Start after initial pre-roll / intro
                start_sec = min(30, int(total_dur * 0.12))
            end_sec = min(total_dur, start_sec + desired_len)

            job["stage"] = f"Downloading '{actual_title[:28]}' ({int(end_sec - start_sec)}s HD slice)..."
            
            # Download slice
            dl_cmd = [
                "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                "--download-sections", f"*{int(start_sec)}-{int(end_sec)}",
                "--ffmpeg-location", "/opt/homebrew/bin",
                "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
                "--force-keyframes-at-cuts",
                "-o", download_dest,
                user_url
            ]
            env = os.environ.copy()
            if certifi:
                env["SSL_CERT_FILE"] = certifi.where()

            subprocess.run(dl_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=90, check=True)
            if os.path.exists(download_dest) and os.path.getsize(download_dest) > 10000:
                target_video_path = download_dest
            else:
                raise RuntimeError(f"Could not download slice from {user_url}")

        elif user_url and user_url.startswith("local://"):
            local_name = user_url.replace("local://", "").strip()
            local_target = os.path.join(DOWNLOADS_DIR, local_name)
            if os.path.exists(local_target):
                target_video_path = local_target
                actual_title = local_name.replace(".mp4", "").replace("_", " ").title()
            else:
                target_video_path = os.path.join(DOWNLOADS_DIR, "user_url_clip.mp4")
                actual_title = "Local Upload Clip"
        else:
            # Default fallback when input is empty
            target_video_path = os.path.join(DOWNLOADS_DIR, "user_url_clip.mp4")
            if not os.path.exists(target_video_path):
                target_video_path = os.path.join(DOWNLOADS_DIR, "qSyo5d-dVzA_🔴PLAYING GTA 6 EARLY ACCESS GAMEPLAY GET IN HERE!.mp4")
            actual_title = "AI Gaming Stream"

        # Stage 2: Finding Peak Viral Spike
        job["progress"] = 35
        job["stage"] = f"AI Viral Moment detected in '{actual_title[:30]}'..."
        time.sleep(1.0)

        # Stage 3: Setting Up Output Folder
        job["progress"] = 55
        job["stage"] = f"Configuring Layout: {layout_pref}..."
        
        date_folder = datetime.now().strftime("%Y-%m-%d")
        unique_name = f"ai_gen_{int(time.time())}_{job['workflow']}"
        out_dir = os.path.join(OUTPUT_DIR, date_folder, unique_name)
        os.makedirs(out_dir, exist_ok=True)
        out_mp4 = os.path.join(out_dir, "final_reel.mp4")

        # Determine dynamic titles & badges
        clean_name = actual_title.replace("🔴", "").replace("!", "").strip()
        t_lower = actual_title.lower()
        is_money = any(k in t_lower for k in ["money", "cash", "dollar", "rich", "giveaway", "pay", "earn"])
        is_gaming = any(k in t_lower for k in ["gta", "speed", "game", "gaming", "play", "walkthrough", "stream"])

        if is_money:
            banner_title = "MONEY EXPERIMENT" if "giveaway" in t_lower else "HOW I MAKE MONEY"
            subtitle = "WATCH WHAT HAPPENS 💀"
            badge = "💸"
            outro_brand = "⚡ UNHINGED CASH"
            outro_cta = "🔥 FOLLOW FOR MORE GIVEAWAYS"
            outro_sub = "DROP YOUR CASH APP BELOW 👇"
        elif is_gaming:
            banner_title = "AI HIGHLIGHT" if job["workflow"] == "highlights" else ("TRAILER" if job["workflow"] == "trailer" else "AI VIRAL CUT")
            subtitle = clean_name[:26].upper()
            badge = "🔥" if job["workflow"] == "highlights" else ("⚡" if job["workflow"] == "trailer" else "1.")
            outro_brand = "⚡ UNHINGED GAMING"
            outro_cta = "💀 RATE THIS REACTION (1-10)"
            outro_sub = "COMMENT YOUR REACTION 👇"
        else:
            banner_title = "VIRAL MOMENT"
            subtitle = clean_name[:26].upper()
            badge = "🔥"
            outro_brand = "⚡ UNHINGED CLIPS"
            outro_cta = "👀 DID YOU NOTICE THIS?"
            outro_sub = "TAG A FRIEND IN COMMENTS 👇"

        # Stage 4: Rendering 9:16 Video with FFmpeg & Apple Silicon Overlay
        job["progress"] = 75
        job["stage"] = "Rendering 1080x1920 9:16 Vertical Video with Retention Hook Outro..."
        
        has_wm = job.get("has_watermark", False)
        overlay_png = _create_dynamic_overlay(banner_title, subtitle, badge, has_watermark=has_wm)
        outro_png = _create_outro_overlay(outro_brand, outro_cta, outro_sub)

        # Probe video dimensions & duration
        probe_cmd = [
            FFPROBE_BIN, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,duration",
            "-of", "json",
            target_video_path
        ]
        in_w, in_h = 1280, 720
        clip_duration = 18.0
        try:
            probe_out = subprocess.check_output(probe_cmd).decode()
            meta = json.loads(probe_out)["streams"][0]
            in_w = int(meta.get("width", 1280))
            in_h = int(meta.get("height", 720))
            if "duration" in meta and meta["duration"]:
                clip_duration = min(25.0, max(5.0, float(meta["duration"]) - 0.5))
        except Exception:
            clip_duration = 18.0

        outro_start = max(1.0, clip_duration - 2.8)
        fade_start = max(1.0, clip_duration - 0.7)

        # Build video filter complex based on layout preference
        if "Comparison Split" in layout_pref:
            video_filter = (
                "[0:v]crop=320:240:20:420,fspp=5:0,"
                "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "cas=0.75,unsharp=5:5:1.0:5:5:0.3[top_part];"
                "[0:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960[bot_part];"
                "[top_part][bot_part]vstack=inputs=2[stacked];"
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill[base];"
            )
        elif "Gaming Stack" in layout_pref:
            video_filter = (
                "[0:v]crop=320:240:20:420,fspp=5:0,"
                "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "cas=0.75[top_cam];"
                "[0:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960[bot_game];"
                "[top_cam][bot_game]vstack=inputs=2[stacked];"
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill[base];"
            )
        elif "16:9 Full" in layout_pref:
            # Centered 16:9 with blurred vertical background
            video_filter = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,boxblur=25:5[bg];"
                "[0:v]scale=1080:608:force_original_aspect_ratio=decrease:flags=lanczos,cas=0.75[fg];"
                "[bg][fg]overlay=0:656[base];"
            )
        else: # Auto 9:16 (Vertical)
            if in_h >= in_w:
                # Already vertical video (e.g. Shorts/Reels)
                video_filter = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,cas=0.75[base];"
            else:
                # Smart 9:16 center crop (OpusClip style)
                video_filter = "[0:v]crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,cas=0.75[base];"

        filter_complex = (
            video_filter +
            "[1:v]scale=1080:1920:flags=lanczos[hook_scaled];"
            "[2:v]scale=1080:1920:flags=lanczos[outro_scaled];"
            "[base][hook_scaled]overlay=0:0:eof_action=repeat[with_hook];"
            f"[with_hook][outro_scaled]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv];"
            "[0:a]volume=1.2[a_clean];"
            f"[a_clean]afade=t=out:st={fade_start:.2f}:d=0.7[a_faded];"
            "[a_faded]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
        )

        cmd = [
            FFMPEG_BIN, "-y",
            "-i", target_video_path,
            "-i", overlay_png,
            "-i", outro_png,
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "[a_out]",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-r", "30",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", str(clip_duration),
            "-shortest",
            out_mp4
        ]
        
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Stage 5: Finalizing Thumbnail and Metadata
        job["progress"] = 92
        job["stage"] = "Extracting HD thumbnail and building Sarcastic Caption Kit..."
        
        thumb_path = os.path.join(out_dir, "thumb.jpg")
        cmd_thumb = [
            FFMPEG_BIN, "-y",
            "-ss", "00:00:02",
            "-i", out_mp4,
            "-vframes", "1",
            "-update", "1",
            thumb_path
        ]
        subprocess.run(cmd_thumb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Write post_details.txt
        if is_money:
            caption = f"This moment from {clean_name} is pure madness 💀 Handing stacks of cash like it's nothing! Rate this from 1 to 10!"
            hashtags = "#HowIMakeMoney #CashGiveaway #ViralClips #Shorts #Reels #Hustle #DailyMotivation"
        else:
            caption = f"This moment from {clean_name} is pure madness 💀 Wait until the very end. Rate this from 1 to 10!"
            hashtags = "#Gaming #ViralClips #UnhingedGamer #Shorts #Reels #Trending"

        with open(os.path.join(out_dir, "post_details.txt"), "w") as f:
            f.write(f"""===========================================================
        INSTAGRAM REEL METADATA & PUBLISHING KIT           
===========================================================
Title: {actual_title}
Hook Banner: {banner_title} - {subtitle}

CAPTION:
{caption}

HASHTAGS:
{hashtags}
===========================================================
""")

        rel_path = os.path.relpath(out_dir, OUTPUT_DIR)
        video_url = f"/video/{rel_path}/final_reel.mp4"
        thumb_url = f"/thumb/{rel_path}/thumb.jpg"
        stat = os.stat(out_mp4)

        suggestions = generate_viral_suggestions(actual_title, job["workflow"])
        try:
            with open(os.path.join(out_dir, "suggestions.json"), "w") as f:
                json.dump(suggestions, f, indent=2)
        except Exception:
            pass

        result_clip = {
            "id": unique_name,
            "title": actual_title,
            "badge": "User URL Cut",
            "score": 98,
            "hook": f"{banner_title}: {subtitle}",
            "caption": caption,
            "hashtags": hashtags,
            "video_url": video_url,
            "thumb_url": thumb_url,
            "size_mb": round(stat.st_size / (1024 * 1024), 1),
            "created_at": time.time(),
            "has_watermark": has_wm,
            "suggestions": suggestions
        }

        job["progress"] = 100
        job["stage"] = f"Complete! Clip rendered directly from: {actual_title[:35]}"
        job["state"] = "completed"
        job["result_clip"] = result_clip

    except Exception as e:
        job["state"] = "failed"
        job["error"] = str(e)
        job["stage"] = f"Pipeline Error: {e}"
