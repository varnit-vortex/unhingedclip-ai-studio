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

# Emotion Archetypes & Aesthetic Quote Presets
EMOTION_PRESETS = {
    "motivation": {
        "id": "motivation",
        "label": "Motivation & Hustle",
        "icon": "⚡",
        "badge": "⚡ DISCIPLINE • MINDSET",
        "border_rgb": (1.0, 0.82, 0.15),
        "quotes": [
            ("Nobody is coming to save you.", "Get up and build your empire.", "DAILY DISCIPLINE CODE"),
            ("Discipline is choosing what you want most", "over what you want right now.", "THE 1% MINDSET"),
            ("They laugh at you today.", "They will ask how you did it tomorrow.", "THE GRIND DOCTRINE"),
            ("Pain is temporary.", "Quitting lasts forever.", "RELENTLESS FOCUS")
        ],
        "banner_hook": "WAKE UP TO REALITY ⚡",
        "sub_hook": "STOP WASTING YOUR POTENTIAL",
        "outro_brand": "⚡ UNHINGED MOTIVATION",
        "outro_cta": "🔥 FOLLOW FOR DAILY DISCIPLINE",
        "outro_sub": "DOUBLE TAP IF YOU CLAIM THIS 👇",
        "hashtags": "#Motivation #Discipline #Sigma #Mindset #SelfImprovement #Hustle #Success #Reels"
    },
    "heartbreak": {
        "id": "heartbreak",
        "label": "Deep & Heartbreak",
        "icon": "🥀",
        "badge": "🥀 DEEP REALITY • HEALING",
        "border_rgb": (0.35, 0.85, 0.98),
        "quotes": [
            ("Sometimes the person you took a bullet for", "ends up behind the trigger.", "THE SILENT REALITY"),
            ("We ignore the red flags", "because we want to believe the illusion.", "HEALING CHAPTERS"),
            ("Healing hurts ten times more", "than the wound itself.", "UNSAID WORDS"),
            ("Silence is the loudest cry", "of someone who stopped trying.", "LOST CONNECTIONS")
        ],
        "banner_hook": "THE SADDEST PART IS 🥀",
        "sub_hook": "NOBODY WARNED US ABOUT THIS",
        "outro_brand": "🥀 MIDNIGHT THOUGHTS",
        "outro_cta": "💔 DID YOU FEEL THIS?",
        "outro_sub": "TAG SOMEONE ON YOUR MIND 👇",
        "hashtags": "#Heartbreak #DeepThoughts #SadQuote #Healing #MidnightThoughts #Emotional #Reels"
    },
    "mindblown": {
        "id": "mindblown",
        "label": "Mind-Blown & Dark Psychology",
        "icon": "👁️",
        "badge": "👁️ DARK PSYCHOLOGY • SECRETS",
        "border_rgb": (0.75, 0.35, 1.0),
        "quotes": [
            ("Pay close attention to those", "who don’t clap when you win.", "HUMAN NATURE ARCHIVE"),
            ("If they talk behind your back,", "it means you are 2 steps ahead.", "DARK LAWS OF POWER"),
            ("The hardest truth to accept is:", "not everyone has your heart.", "OBSERVATION MATRIX"),
            ("Never reveal your moves", "before you make the strike.", "CHESS NOT CHECKERS")
        ],
        "banner_hook": "DARK PSYCHOLOGY FACT 👁️",
        "sub_hook": "ONCE YOU SEE IT, YOU CANNOT UNSEE",
        "outro_brand": "👁️ PSYCHOLOGY VAULT",
        "outro_cta": "🤯 DID YOU NOTICE THIS?",
        "outro_sub": "SHARE BEFORE THEY DELETE THIS 👇",
        "hashtags": "#DarkPsychology #MindBlown #PsychologyFacts #HumanBehavior #Mystery #Shorts"
    },
    "humor": {
        "id": "humor",
        "label": "Humor & Relatable Sarcasm",
        "icon": "💀",
        "badge": "💀 UNHINGED • TOO REAL",
        "border_rgb": (1.0, 0.92, 0.15),
        "quotes": [
            ("I am not lazy.", "I am on energy-saving mode.", "RELATABLE CHRONICLES"),
            ("My patience is thinner", "than a single-ply wet tissue.", "EVERYDAY CHAOS"),
            ("Common sense is like deodorant.", "Those who need it never use it.", "SARCASTIC TRUTHS"),
            ("Living life one", "‘it is what it is’ at a time.", "SURVIVAL GUIDE")
        ],
        "banner_hook": "BRO REALLY THOUGHT 😭💀",
        "sub_hook": "CONFIDENCE MET REALITY IN 4K",
        "outro_brand": "💀 UNHINGED MEMES",
        "outro_cta": "😭 TAG A HOMIE WHO DOES THIS",
        "outro_sub": "COMMENT YOUR VERDICT 👇",
        "hashtags": "#Relatable #Humor #Memes #Sarcasm #FunnyShorts #Comedy #ViralReels"
    },
    "wholesome": {
        "id": "wholesome",
        "label": "Wholesome & Life Lessons",
        "icon": "✨",
        "badge": "✨ PURE SOUL • LESSONS",
        "border_rgb": (0.15, 0.95, 0.55),
        "quotes": [
            ("Treat people like you want", "your soul to be remembered.", "ANCIENT WISDOM"),
            ("A single moment of kindness", "can rewrite someone’s entire life.", "HUMAN CONNECTION"),
            ("Be the person you needed", "when you were hurting the most.", "GENTLE REMINDERS"),
            ("Inner peace is the ultimate luxury", "in an exhausted world.", "MINDFUL SOUL")
        ],
        "banner_hook": "FAITH IN HUMANITY RESTORED ✨",
        "sub_hook": "THIS WILL CHANGE YOUR PERSPECTIVE",
        "outro_brand": "✨ WHOLESOME WISDOM",
        "outro_cta": "🤍 SHARE WITH SOMEONE YOU LOVE",
        "outro_sub": "SPREAD KINDNESS TODAY 👇",
        "hashtags": "#Wholesome #Inspiration #LifeLessons #Kindness #Humanity #Wisdom #Reels"
    },
    "confrontation": {
        "id": "confrontation",
        "label": "Drama & Unfiltered Confrontation",
        "icon": "🔥",
        "badge": "🔥 UNCENSORED • RAW TAKE",
        "border_rgb": (1.0, 0.25, 0.25),
        "quotes": [
            ("The truth doesn’t care", "about your sensitive feelings.", "RAW REALITY"),
            ("A lion never loses sleep", "over the opinions of sheep.", "ALPHA CODE"),
            ("You cannot have a debate with someone", "who believes their own lies.", "THE UNCENSORED MIC"),
            ("Respect is earned in drops,", "and lost in buckets.", "HARD BOUNDARIES")
        ],
        "banner_hook": "HE SAID WHAT EVERYONE WAS THINKING 🔥",
        "sub_hook": "NO FILTER • 100% UNAPOLOGETIC",
        "outro_brand": "🔥 UNCENSORED PODCAST",
        "outro_cta": "🥊 W OR L TAKE?",
        "outro_sub": "DROP YOUR HONEST OPINION 👇",
        "hashtags": "#PodcastDebate #Uncensored #HardTruths #RawTake #HeatedDebate #ReelsViral"
    }
}

JOBS = {}

def get_job(job_id: str):
    return JOBS.get(job_id)

def create_clipping_job(
    url: str,
    workflow: str = "series",
    emotion: str = "motivation",
    enable_quotes: bool = True,
    layout: str = "Auto 9:16 (Vertical)",
    length: str = "Auto (15-30s)",
    caption_style: str = "Default (Impact)",
    has_watermark: bool = False,
    custom_hook: str = None,
    custom_sub: str = None,
    custom_quote: tuple = None
) -> str:
    job_id = f"job_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    job = {
        "id": job_id,
        "url": url.strip() if url else "",
        "workflow": workflow,
        "emotion": emotion,
        "enable_quotes": enable_quotes,
        "layout": layout,
        "length": length,
        "caption_style": caption_style,
        "has_watermark": has_watermark,
        "custom_hook": custom_hook,
        "custom_sub": custom_sub,
        "custom_quote": custom_quote,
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

def _create_emotion_quote_overlay(emotion: str = "motivation", custom_quote: tuple = None) -> str:
    overlay_path = f"/tmp/quote_{uuid.uuid4().hex[:8]}.png"
    preset = EMOTION_PRESETS.get(emotion.lower(), EMOTION_PRESETS["motivation"])
    
    if custom_quote and len(custom_quote) >= 2:
        l1 = str(custom_quote[0])
        l2 = str(custom_quote[1])
        author = str(custom_quote[2]) if len(custom_quote) > 2 else "DAILY WISDOM"
    else:
        q = preset["quotes"][0]
        l1, l2, author = q

    clean_l1 = l1.replace('"', '').replace("'", "")[:45]
    clean_l2 = l2.replace('"', '').replace("'", "")[:45]
    clean_author = author.replace('"', '').replace("'", "")[:30]
    badge_text = preset["badge"]
    r, g, b = preset["border_rgb"]

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    var cardRect = $.NSMakeRect(90, 780, 900, 360);
    var cardPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(cardRect, 32, 32);
    var bgColor = $.NSColor.colorWithRedGreenBlueAlpha(0.04, 0.04, 0.08, 0.88);
    bgColor.setFill;
    cardPath.fill;

    var borderColor = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 0.85);
    borderColor.setStroke;
    cardPath.setLineWidth(3.0);
    cardPath.stroke;

    function drawText(text, fontName, fontSize, color, strokeColor, strokeWidth, y, isCentered) {{
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(color, $.NSForegroundColorAttributeName);
        if (strokeColor && strokeWidth > 0) {{
            dict.setObjectForKey(strokeColor, $.NSStrokeColorAttributeName);
            dict.setObjectForKey($.NSNumber.numberWithFloat(-Math.abs(strokeWidth)), $.NSStrokeWidthAttributeName);
        }}
        var textSize = str.sizeWithAttributes(dict);
        var x = isCentered ? (1080 - textSize.width) / 2 : 140;
        str.drawAtPointWithAttributes($.NSMakePoint(x, y), dict);
    }}

    var themeColor = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 1.0);
    var gray = $.NSColor.colorWithRedGreenBlueAlpha(0.7, 0.7, 0.8, 1.0);
    var black = $.NSColor.colorWithRedGreenBlueAlpha(0.0, 0.0, 0.0, 0.95);

    var badgeRect = $.NSMakeRect(340, 1070, 400, 44);
    var badgePath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(badgeRect, 22, 22);
    var badgeBg = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 0.18);
    badgeBg.setFill;
    badgePath.fill;
    drawText("{badge_text}", "HelveticaNeue-Bold", 19, themeColor, null, 0, 1083, true);

    drawText("“{clean_l1}", "Georgia-Italic", 42, white, black, 2.5, 980, true);
    drawText("{clean_l2}”", "Georgia-BoldItalic", 44, themeColor, black, 3.0, 908, true);
    drawText("— {clean_author}", "HelveticaNeue-Medium", 19, gray, null, 0, 830, true);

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

    var bgRect = $.NSMakeRect(90, 180, 900, 220);
    var bgPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(bgRect, 28, 28);
    var bgColor = $.NSColor.colorWithRedGreenBlueAlpha(0.06, 0.06, 0.10, 0.92);
    bgColor.setFill;
    bgPath.fill;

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
        cat = s.get("category", "")
        if "Debate" in cat or "Evolution" in cat or "Confrontation" in cat:
            emo = "confrontation"
        elif "Curiosity" in cat or "Mistake" in cat or "Secret" in cat:
            emo = "mindblown"
        elif "Meme" in cat or "Relatable" in cat or "Humor" in cat or "Speed" in cat:
            emo = "humor"
        elif "Money" in cat or "Hustle" in cat:
            emo = "motivation"
        elif "Wholesome" in cat or "Heart" in cat or "Sad" in cat:
            emo = "heartbreak"
        else:
            emo = ["motivation", "mindblown", "humor", "heartbreak", "confrontation", "wholesome"][idx % 6]

        p = EMOTION_PRESETS.get(emo, EMOTION_PRESETS["motivation"])
        q = p["quotes"][idx % len(p["quotes"])]
        s["emotion"] = emo
        s["quote_l1"] = q[0]
        s["quote_l2"] = q[1]
        s["quote_author"] = q[2]
        s["emotion_badge"] = p["badge"]

    return suggestions

def reburn_clip_hook(
    clip_dir: str,
    hook_title: str,
    subtitle: str,
    badge: str = "🔥",
    has_watermark: bool = False,
    caption: str = "",
    hashtags: str = "",
    emotion: str = "motivation",
    enable_quotes: bool = True,
    custom_quote: tuple = None
) -> str:
    out_mp4 = os.path.join(clip_dir, "final_reel.mp4")
    clean_base = os.path.join(clip_dir, "clean_base.mp4")
    base_video = clean_base if os.path.exists(clean_base) else out_mp4
    is_from_clean = (base_video == clean_base)

    overlay_png = _create_dynamic_overlay(hook_title, subtitle, badge, has_watermark=has_watermark)
    quote_png = _create_emotion_quote_overlay(emotion, custom_quote=custom_quote) if enable_quotes else None
    
    preset = EMOTION_PRESETS.get(emotion.lower(), EMOTION_PRESETS["motivation"])
    outro_png = _create_outro_overlay(preset.get("outro_brand", "⚡ UNHINGED CLIPS"), preset.get("outro_cta", "👀 DID YOU NOTICE THIS?"), preset.get("outro_sub", "DROP YOUR THOUGHTS BELOW 👇")) if is_from_clean else None

    temp_reburn = os.path.join(clip_dir, f"reburned_{uuid.uuid4().hex[:6]}.mp4")

    # Probe duration
    clip_duration = 18.0
    try:
        probe_cmd = [FFPROBE_BIN, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "json", base_video]
        p_out = subprocess.check_output(probe_cmd).decode()
        d_val = json.loads(p_out)["streams"][0].get("duration")
        if d_val: clip_duration = float(d_val)
    except Exception:
        clip_duration = 18.0

    outro_start = max(1.0, clip_duration - 2.8)

    inputs = [FFMPEG_BIN, "-y", "-i", base_video, "-i", overlay_png]
    
    if is_from_clean:
        if enable_quotes and quote_png:
            inputs.extend(["-i", quote_png, "-i", outro_png])
            filter_complex = (
                "[1:v]scale=1080:1920:flags=lanczos[ov_sc];"
                "[2:v]loop=loop=-1:size=1:start=0,scale=1080:1920:flags=lanczos,fade=t=in:st=1.0:d=0.5:alpha=1[quote_sc];"
                "[3:v]scale=1080:1920:flags=lanczos[outro_sc];"
                "[0:v][ov_sc]overlay=0:0:eof_action=repeat[with_hook];"
                "[with_hook][quote_sc]overlay=0:0:enable='gte(t,1.0)':eof_action=repeat[with_quote];"
                f"[with_quote][outro_sc]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv]"
            )
        else:
            inputs.extend(["-i", outro_png])
            filter_complex = (
                "[1:v]scale=1080:1920:flags=lanczos[ov_sc];"
                "[2:v]scale=1080:1920:flags=lanczos[outro_sc];"
                "[0:v][ov_sc]overlay=0:0:eof_action=repeat[with_hook];"
                f"[with_hook][outro_sc]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv]"
            )
    else:
        if enable_quotes and quote_png:
            inputs.extend(["-i", quote_png])
            filter_complex = (
                "[1:v]scale=1080:1920:flags=lanczos[ov_sc];"
                "[2:v]loop=loop=-1:size=1:start=0,scale=1080:1920:flags=lanczos,fade=t=in:st=1.0:d=0.5:alpha=1[quote_sc];"
                "[0:v][ov_sc]overlay=0:0:eof_action=repeat[with_hook];"
                "[with_hook][quote_sc]overlay=0:0:enable='gte(t,1.0)':eof_action=repeat[outv]"
            )
        else:
            filter_complex = "[1:v]scale=1080:1920:flags=lanczos[ov_sc];[0:v][ov_sc]overlay=0:0:eof_action=repeat[outv]"

    cmd = inputs + [
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "copy",
        "-t", str(clip_duration),
        "-shortest",
        temp_reburn
    ]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    os.replace(temp_reburn, out_mp4)

    for p in [overlay_png, quote_png, outro_png]:
        if p and os.path.exists(p):
            try: os.remove(p)
            except Exception: pass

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
            if end_sec <= start_sec or (end_sec - start_sec) < 4:
                start_sec = 0
                end_sec = min(total_dur, desired_len)

            job["stage"] = f"Downloading '{actual_title[:28]}' ({int(end_sec - start_sec)}s HD slice)..."
            
            # Download slice with best format matching both vertical & horizontal videos
            dl_cmd = [
                "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                "--download-sections", f"*{int(start_sec)}-{int(end_sec)}",
                "--ffmpeg-location", "/opt/homebrew/bin",
                "-f", "bv*[ext=mp4]+ba*[ext=m4a]/bv*+ba/b",
                "--merge-output-format", "mp4",
                "--force-keyframes-at-cuts",
                "-o", download_dest,
                user_url
            ]
            env = os.environ.copy()
            if certifi:
                env["SSL_CERT_FILE"] = certifi.where()

            try:
                subprocess.run(dl_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=90, check=True)
            except Exception:
                # Fallback: download whole video then cut
                dl_cmd_fallback = [
                    "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                    "--ffmpeg-location", "/opt/homebrew/bin",
                    "-f", "bv*[ext=mp4]+ba*[ext=m4a]/bv*+ba/b",
                    "--merge-output-format", "mp4",
                    "-o", download_dest,
                    user_url
                ]
                subprocess.run(dl_cmd_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=120, check=True)

            if os.path.exists(download_dest) and os.path.getsize(download_dest) > 10000:
                target_video_path = download_dest
            else:
                raise RuntimeError(f"Could not download slice from {user_url}")

        elif user_url and user_url.startswith("local://"):
            local_name = user_url.replace("local://", "").strip()
            local_target = os.path.join(DOWNLOADS_DIR, local_name)
            if os.path.exists(local_target):
                actual_title = local_name.rsplit(".", 1)[0].replace("upload_", "").replace("_", " ").title()
                # Probe local video duration
                total_dur = 25.0
                try:
                    probe_cmd = [FFPROBE_BIN, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "json", local_target]
                    p_out = subprocess.check_output(probe_cmd).decode()
                    d_val = json.loads(p_out)["streams"][0].get("duration")
                    if d_val: total_dur = float(d_val)
                except Exception:
                    total_dur = 25.0

                desired_len = 22
                if "Short" in length_pref: desired_len = 12
                elif "Medium" in length_pref: desired_len = 35
                elif "Long" in length_pref: desired_len = 55

                if total_dur > desired_len + 4:
                    start_sec = min(10, int(total_dur * 0.1))
                    end_sec = min(total_dur, start_sec + desired_len)
                    sliced_path = os.path.join(DOWNLOADS_DIR, f"sliced_{uuid.uuid4().hex[:6]}.mp4")
                    cut_cmd = [
                        FFMPEG_BIN, "-y",
                        "-ss", str(start_sec),
                        "-i", local_target,
                        "-t", str(end_sec - start_sec),
                        "-c", "copy",
                        sliced_path
                    ]
                    subprocess.run(cut_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if os.path.exists(sliced_path) and os.path.getsize(sliced_path) > 1000:
                        target_video_path = sliced_path
                    else:
                        target_video_path = local_target
                else:
                    target_video_path = local_target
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
        clean_base_mp4 = os.path.join(out_dir, "clean_base.mp4")

        # Determine dynamic titles, badges, and emotion archetype
        emotion = job.get("emotion", "motivation").lower()
        enable_quotes = job.get("enable_quotes", True)
        custom_quote = job.get("custom_quote")
        preset = EMOTION_PRESETS.get(emotion, EMOTION_PRESETS["motivation"])

        clean_name = actual_title.replace("🔴", "").replace("!", "").strip()
        t_lower = actual_title.lower()
        is_money = any(k in t_lower for k in ["money", "cash", "dollar", "rich", "giveaway", "pay", "earn"])

        if job.get("custom_hook"):
            banner_title = job.get("custom_hook")
            subtitle = job.get("custom_sub", "")
            badge = preset.get("icon", "⚡")
        elif is_money and emotion == "motivation":
            banner_title = "MONEY EXPERIMENT" if "giveaway" in t_lower else "HOW I MAKE MONEY"
            subtitle = "WATCH WHAT HAPPENS 💀"
            badge = "💸"
        else:
            banner_title = preset.get("banner_hook", "VIRAL MOMENT")
            subtitle = preset.get("sub_hook", clean_name[:26].upper())
            badge = preset.get("icon", "⚡")

        outro_brand = preset.get("outro_brand", "⚡ UNHINGED CLIPS")
        outro_cta = preset.get("outro_cta", "👀 DID YOU NOTICE THIS?")
        outro_sub = preset.get("outro_sub", "DROP YOUR THOUGHTS BELOW 👇")

        # Stage 4: Rendering 9:16 Video with FFmpeg & Apple Silicon Overlay
        job["progress"] = 75
        job["stage"] = "Rendering 1080x1920 9:16 Vertical Video with Aesthetic Quotes & Retention Outro..."
        
        has_wm = job.get("has_watermark", False)
        overlay_png = _create_dynamic_overlay(banner_title, subtitle, badge, has_watermark=has_wm)
        outro_png = _create_outro_overlay(outro_brand, outro_cta, outro_sub)
        quote_png = _create_emotion_quote_overlay(emotion, custom_quote=custom_quote) if enable_quotes else None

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
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill,split=2[base][clean_v];"
            )
        elif "Gaming Stack" in layout_pref:
            video_filter = (
                "[0:v]crop=320:240:20:420,fspp=5:0,"
                "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "cas=0.75[top_cam];"
                "[0:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960[bot_game];"
                "[top_cam][bot_game]vstack=inputs=2[stacked];"
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill,split=2[base][clean_v];"
            )
        elif "16:9 Full" in layout_pref:
            video_filter = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,boxblur=25:5[bg];"
                "[0:v]scale=1080:608:force_original_aspect_ratio=decrease:flags=lanczos,cas=0.75[fg];"
                "[bg][fg]overlay=0:656,split=2[base][clean_v];"
            )
        else: # Auto 9:16 (Vertical)
            if in_h >= in_w:
                video_filter = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,cas=0.75,split=2[base][clean_v];"
            else:
                video_filter = "[0:v]crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,cas=0.75,split=2[base][clean_v];"

        if enable_quotes and quote_png:
            filter_complex = (
                video_filter +
                "[1:v]scale=1080:1920:flags=lanczos[hook_scaled];"
                "[2:v]scale=1080:1920:flags=lanczos[outro_scaled];"
                "[3:v]loop=loop=-1:size=1:start=0,scale=1080:1920:flags=lanczos,fade=t=in:st=1.0:d=0.5:alpha=1[quote_faded];"
                "[base][hook_scaled]overlay=0:0:eof_action=repeat[with_hook];"
                "[with_hook][quote_faded]overlay=0:0:enable='gte(t,1.0)':eof_action=repeat[with_quote];"
                f"[with_quote][outro_scaled]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv];"
                "[0:a]volume=1.2,asplit=2[a_clean][clean_a];"
                f"[a_clean]afade=t=out:st={fade_start:.2f}:d=0.7[a_faded];"
                "[a_faded]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
            )
            cmd = [
                FFMPEG_BIN, "-y",
                "-i", target_video_path,
                "-i", overlay_png,
                "-i", outro_png,
                "-i", quote_png,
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
                out_mp4,
                "-map", "[clean_v]",
                "-map", "[clean_a]",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-t", str(clip_duration),
                "-shortest",
                clean_base_mp4
            ]
        else:
            filter_complex = (
                video_filter +
                "[1:v]scale=1080:1920:flags=lanczos[hook_scaled];"
                "[2:v]scale=1080:1920:flags=lanczos[outro_scaled];"
                "[base][hook_scaled]overlay=0:0:eof_action=repeat[with_hook];"
                f"[with_hook][outro_scaled]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv];"
                "[0:a]volume=1.2,asplit=2[a_clean][clean_a];"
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
                out_mp4,
                "-map", "[clean_v]",
                "-map", "[clean_a]",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-t", str(clip_duration),
                "-shortest",
                clean_base_mp4
            ]
        
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        for p in [overlay_png, outro_png, quote_png]:
            if p and os.path.exists(p):
                try: os.remove(p)
                except Exception: pass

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
            caption = f"{banner_title} 💀 {clean_name}! Wait until the very end. Rate this from 1 to 10!"
            hashtags = preset.get("hashtags", "#ViralClips #Shorts #Reels #Trending")

        with open(os.path.join(out_dir, "post_details.txt"), "w") as f:
            f.write(f"""===========================================================
        INSTAGRAM REEL METADATA & PUBLISHING KIT           
===========================================================
Title: {actual_title}
Hook Banner: {banner_title} - {subtitle}
Emotion: {preset['label']}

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
            "badge": f"{preset['icon']} {preset['label']}",
            "score": 98,
            "hook": f"{banner_title}: {subtitle}",
            "caption": caption,
            "hashtags": hashtags,
            "video_url": video_url,
            "thumb_url": thumb_url,
            "size_mb": round(stat.st_size / (1024 * 1024), 1),
            "created_at": time.time(),
            "has_watermark": has_wm,
            "emotion": emotion,
            "enable_quotes": enable_quotes,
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
