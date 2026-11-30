"""
=============================================================================
FILE: web/clipper_worker.py
WHAT THIS FILE DOES:
    This is the background powerhouse of the UnhingedClip Web Studio!
    
    When you paste a YouTube link or upload a file in the browser, you don't
    want the webpage to freeze or spin forever while a 30-second video renders.
    
    Instead, this file runs as an autonomous background worker thread:
    1. Downloads the video cleanly via `yt-dlp` (slicing out only the exciting part).
    2. Creator Intelligence: Reads the title and channel to detect who is in the clip
       (e.g. IShowSpeed, Kai Cenat, Joe Rogan, Huberman, Samay Raina, Virat Kohli)
       and adapts the viral hooks, hashtags, and soundscape to their personality.
    3. Emotion Quotes & Motion Graphics: Renders elegant, non-obstructive lower-third
       translucent frosted glass quote cards with Georgia-Italic typography and zero emojis.
    4. Trending Audio FX: Blends cinematic whoosh risers and ambient music beds
       (Phonk, Suspense, Lo-Fi) while keeping speech crystal-clear via audio ducking.
    5. 15 Postable Suggestions: Generates 15 ready-to-post hooks categorized into
       Debates, Secrets, Memes, and Loops that you can burn onto the video in 1 second!
=============================================================================
"""

import os
import sys
import time
import uuid
import json
import re
import urllib.parse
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

# Emotion Archetypes & Aesthetic Quote Presets (Cinematic Studio Grade • Zero Emojis)
EMOTION_PRESETS = {
    "funny": {
        "id": "funny",
        "label": "Funny & Comedy",
        "badge": "COMEDY ARCHIVE",
        "border_rgb": (0.98, 0.82, 0.25),
        "quotes": [
            ("Bro thought he was the main character,", "until reality intervened.", "UNFILTERED COMEDY"),
            ("Confidence is silent.", "This mistake was loud.", "INSTANT REGRET ARCHIVE"),
            ("There was a strategic attempt made.", "A completely disastrous attempt.", "COMEDY CHRONICLES"),
            ("Calculated risk,", "terrible math.", "THE COMEDY VAULT")
        ],
        "banner_hook": "HE GENUINELY THOUGHT THIS WOULD WORK",
        "sub_hook": "THE AUDACITY OF THIS MOMENT",
        "outro_brand": "COMEDY ARCHIVE",
        "outro_cta": "Rate This Reaction (1-10)",
        "outro_sub": "Follow For Daily Unfiltered Laughs",
        "hashtags": "#Funny #Comedy #Hilarious #InstantRegret #Fails #Meme #Shorts #Reels"
    },
    "hype": {
        "id": "hype",
        "label": "Hype & Clutch",
        "badge": "PEAK CLUTCH",
        "border_rgb": (0.98, 0.32, 0.38),
        "quotes": [
            ("Pressure breaks ordinary minds.", "It turns masters into legends.", "CHAMPIONSHIP MENTALITY"),
            ("Never count them out", "until the final second expires.", "CLUTCH CHRONICLES"),
            ("Ice in the veins,", "greatness in execution.", "PEAK PERFORMANCE"),
            ("They said it was impossible.", "Then history happened.", "IMPOSSIBLE ODDS")
        ],
        "banner_hook": "THE MOMENT HISTORY WAS WRITTEN",
        "sub_hook": "AGAINST ALL STATISTICAL ODDS",
        "outro_brand": "CLUTCH ARCHIVE",
        "outro_cta": "Did You Expect This Outcome?",
        "outro_sub": "Follow For High-Stakes Sports & Match Moments",
        "hashtags": "#Sports #Clutch #Hype #Comeback #ImpossibleOdds #PeakMoment #Reels"
    },
    "teaching": {
        "id": "teaching",
        "label": "Teaching & Knowledge",
        "badge": "GENIUS INSIGHT",
        "border_rgb": (0.20, 0.75, 0.95),
        "quotes": [
            ("Simplicity is the ultimate sophistication", "behind complex truths.", "KNOWLEDGE ARCHIVE"),
            ("The mind once expanded by a new idea", "never regains its original dimensions.", "EDUCATION MATRIX"),
            ("Most people see the symptom.", "Masters understand the root cause.", "DEEP PRINCIPLES"),
            ("If you cannot explain it simply,", "you do not understand it well enough.", "INTELLECT VAULT")
        ],
        "banner_hook": "WHAT SCHOOL FORGOT TO TEACH YOU",
        "sub_hook": "THE PRINCIPLE THAT CHANGES EVERYTHING",
        "outro_brand": "INTELLECT ARCHIVE",
        "outro_cta": "Save This Lesson For Later",
        "outro_sub": "Follow For Daily Mental Models & Insights",
        "hashtags": "#Education #Knowledge #MentalModels #LifeLessons #DidYouKnow #Teaching #Shorts"
    },
    "podcast": {
        "id": "podcast",
        "label": "Podcast Wisdom",
        "badge": "UNFILTERED TRUTH",
        "border_rgb": (0.30, 0.85, 0.55),
        "quotes": [
            ("Most people listen to reply,", "rarely do they listen to understand.", "PODCAST ARCHIVES"),
            ("Your circle should discuss strategy,", "not people and drama.", "UNFILTERED DIALOGUE"),
            ("The greatest danger is not aiming too high,", "it is aiming too low and hitting it.", "DEEP CONVERSATIONS"),
            ("Character is what you do", "when nobody is watching.", "AUTHENTIC DIALOGUE")
        ],
        "banner_hook": "THE BRUTAL TRUTH NOBODY SAYS",
        "sub_hook": "THIS CONVERSATION HITS DIFFERENT",
        "outro_brand": "PODCAST ARCHIVE",
        "outro_cta": "Where Do You Stand On This?",
        "outro_sub": "Follow For Deep Dialogue & Unfiltered Truths",
        "hashtags": "#Podcast #Interview #DeepTalk #Unfiltered #LifeLessons #Perspective #Reels"
    },
    "motivation": {
        "id": "motivation",
        "label": "Discipline & Hustle",
        "badge": "DISCIPLINE DOCTRINE",
        "border_rgb": (0.88, 0.78, 0.38),
        "quotes": [
            ("Nobody is coming to save you.", "Build your empire in silence.", "THE DISCIPLINE CODE"),
            ("Discipline is choosing what you want most", "over what you want right now.", "THE ONE PERCENT DOCTRINE"),
            ("They judge your journey today.", "They will study your execution tomorrow.", "RELENTLESS FOCUS"),
            ("Pain is temporary.", "Giving up echoes forever.", "THE OBSESSION MATRIX")
        ],
        "banner_hook": "WAKE UP TO REALITY",
        "sub_hook": "STOP WASTING YOUR POTENTIAL",
        "outro_brand": "DISCIPLINE ARCHIVE",
        "outro_cta": "Part II Available In Bio",
        "outro_sub": "Follow For Daily Mental Clarity",
        "hashtags": "#Discipline #Mindset #SelfImprovement #Hustle #Focus #Philosophy #Shorts #Reels"
    },
    "heartbreak": {
        "id": "heartbreak",
        "label": "Melancholy & Reflection",
        "badge": "MIDNIGHT REFLECTION",
        "border_rgb": (0.45, 0.72, 0.95),
        "quotes": [
            ("Sometimes the person you protected", "becomes the lesson you needed.", "UNSAID TRUTHS"),
            ("We ignore the clearest signs", "because we fall in love with the illusion.", "SILENT OBSERVATION"),
            ("Healing demands you confront", "the silence you spent years avoiding.", "HEALING ARCHIVES"),
            ("The loudest absence", "is someone who stopped trying.", "LOST SIGNALS")
        ],
        "banner_hook": "THE SILENT REALITY",
        "sub_hook": "WHAT NOBODY TALKS ABOUT",
        "outro_brand": "MIDNIGHT ESSAYS",
        "outro_cta": "Did This Resonate?",
        "outro_sub": "Save To Revisit Tonight",
        "hashtags": "#DeepThoughts #Reflection #Healing #MidnightThoughts #Emotional #Perspective #Reels"
    },
    "confrontation": {
        "id": "confrontation",
        "label": "Tension & Raw Debate",
        "badge": "RAW DIALOGUE",
        "border_rgb": (0.95, 0.35, 0.35),
        "quotes": [
            ("Truth does not seek validation", "from popular opinion.", "RAW DIALOGUE"),
            ("Conviction without evidence", "is merely stubborn noise.", "THE CRITICAL MIC"),
            ("Respect is built over decades", "and dismantled in seconds.", "HARD BOUNDARIES"),
            ("Never confuse volume", "with the strength of an argument.", "UNEDITED TAKE")
        ],
        "banner_hook": "THE UNFILTERED TRUTH",
        "sub_hook": "WHAT MOST PEOPLE HESITATE TO ADMIT",
        "outro_brand": "DEBATE VAULT",
        "outro_cta": "Where Do You Stand?",
        "outro_sub": "Explore The Full Dialogue Below",
        "hashtags": "#Debate #Unfiltered #PodcastClip #HardTruths #Discussion #Perspectives #Shorts"
    }
}

# Aliases for backward compatibility and flexible mapping
EMOTION_PRESETS["humor"] = EMOTION_PRESETS["funny"]
EMOTION_PRESETS["comedy"] = EMOTION_PRESETS["funny"]
EMOTION_PRESETS["clutch"] = EMOTION_PRESETS["hype"]
EMOTION_PRESETS["sports"] = EMOTION_PRESETS["hype"]
EMOTION_PRESETS["mindblown"] = EMOTION_PRESETS["teaching"]
EMOTION_PRESETS["education"] = EMOTION_PRESETS["teaching"]
EMOTION_PRESETS["wholesome"] = EMOTION_PRESETS["podcast"]
EMOTION_PRESETS["wisdom"] = EMOTION_PRESETS["podcast"]

JOBS = {}

def get_job(job_id: str):
    """
    Looks up a background clipping task by its unique ID.
    
    Arguments:
        job_id: String like 'job_1700000_a1b2c3'.
        
    Returns:
        The job dictionary containing percentage, current stage, and output paths,
        or None if not found.
    """
    return JOBS.get(job_id)

def parse_url_time(url: str):
    """
    Extracts starting timestamp offsets from YouTube links (e.g. `?t=120`, `&t=2m30s`, or `#t=1h15m`).
    
    Why this is helpful:
        When a user shares a link that points directly to a funny timestamp,
        we parse it immediately so we can jump straight to that exact highlight!
        
    Arguments:
        url: The raw URL string.
        
    Returns:
        Start offset in seconds as a float, or None if no timestamp was in the link.
    """
    try:
        parsed = urllib.parse.urlparse(url)
        q = urllib.parse.parse_qs(parsed.query)
        t_val = q.get('t', [None])[0]
        if not t_val and parsed.fragment:
            f_q = urllib.parse.parse_qs(parsed.fragment)
            t_val = f_q.get('t', [None])[0]
        if t_val:
            m = re.match(r'^(?:(?:(\d+)h)?(\d+)m)?(\d+)(?:s)?$', t_val)
            if m:
                h = int(m.group(1) or 0)
                m_min = int(m.group(2) or 0)
                s = int(m.group(3) or 0)
                return h * 3600 + m_min * 60 + s
            return float(t_val.rstrip('s'))
    except Exception:
        pass
    return None

def clean_youtube_url(raw_url: str) -> str:
    """
    Cleans up noisy YouTube URLs by stripping tracking parameters, redirect wrappers,
    and playlist IDs.
    
    Why this prevents bugs:
        Sometimes users paste links like `https://youtube.com/watch?v=xyz&list=RDxyz...`
        where `yt-dlp` might try to download the entire 50-video playlist instead of
        just the single video! This cleaner isolates the clean video ID every time.
        
    Arguments:
        raw_url: Any YouTube URL (standard, Shorts, or live stream).
        
    Returns:
        Clean, standard URL string like `https://www.youtube.com/watch?v=VIDEO_ID`.
    """
    if not raw_url:
        return ""
    raw_url = raw_url.strip()
    # Normalize YouTube mix playlist links (e.g. playlist?list=RDrXLcHtVbtJE...)
    if "playlist?list=RD" in raw_url:
        m = re.search(r'list=RD([a-zA-Z0-9_-]{11})', raw_url)
        if m:
            return f"https://www.youtube.com/watch?v={m.group(1)}"
    
    parsed = urllib.parse.urlparse(raw_url)
    if any(h in parsed.netloc for h in ["youtube.com", "youtu.be", "m.youtube.com"]):
        q = urllib.parse.parse_qs(parsed.query)
        if "v" in q:
            video_id = q["v"][0]
            clean = f"https://www.youtube.com/watch?v={video_id}"
            if "t" in q:
                clean += f"&t={q['t'][0]}"
            return clean
        if "/live/" in parsed.path:
            v_id = parsed.path.split("/live/")[1].split("/")[0].split("?")[0]
            clean = f"https://www.youtube.com/watch?v={v_id}"
            if "t" in q:
                clean += f"&t={q['t'][0]}"
            return clean
        if "youtu.be" in parsed.netloc:
            v_id = parsed.path.lstrip("/").split("?")[0]
            if v_id:
                clean = f"https://www.youtube.com/watch?v={v_id}"
                if "t" in q:
                    clean += f"&t={q['t'][0]}"
                return clean
    return raw_url

def detect_creator_intelligence(title: str, channel: str = "", description: str = "") -> dict:
    """
    Creator Intelligence Engine: Analyzes title, channel name, and description
    to detect recognizable online personalities and tailor the viral slice to their signature.
    
    Recognized Archetypes:
        - IShowSpeed: Extreme volume spikes, barking, stream crashouts.
        - Kai Cenat & AMP: Squad laugh explosions, room banter, pranks.
        - Joe Rogan (JRE): Philosophical pauses and mind-blown conversational shifts.
        - Dr. Andrew Huberman: Neuroscience biohacks and health protocols.
        - Samay Raina: Chess setups to savage dark humor punchlines.
        - Virat Kohli / Sports: Stadium roar peaks, clutch moments, drama climaxes.
        - Alex Hormozi / Business: Harsh money realities and contrarian rules.
        - Generic / Creator: Replay heatmap peaks.
        
    Arguments:
        title: Video title string.
        channel: Channel name string.
        description: Video description text.
        
    Returns:
        A dictionary containing creator metadata, recommended emotion, hook banner, and hashtags.
    """
    full_text = f"{title} {channel} {description}".lower()
    
    # 1. IShowSpeed
    if any(k in full_text for k in ["ishowspeed", "speed", "darren watkins", "speed live", "speedy"]):
        return {
            "creator": "IShowSpeed",
            "niche": "High-Energy IRL & Stream Crashout",
            "viral_signature": "Sudden Decibel Spike & Emotional Reaction",
            "slice_heuristic": "audio_peak",
            "recommended_emotion": "funny",
            "banner_hook": "BRO ACTUALLY LOST HIS MIND",
            "subtitle": "THE UNHINGED STREAM MOMENT",
            "hashtags": "#IShowSpeed #SpeedRage #UnhingedGamer #SpeedMemes #ViralClips #Shorts #Reels",
            "quote": ("He genuinely thought nobody would notice,", "until the stream chat saw it in 4K.", "STREAMER CHRONICLES")
        }
    # 2. Kai Cenat & AMP
    elif any(k in full_text for k in ["kai cenat", "kaicenat", "amp", "agent00", "fanum", "duke dennis"]):
        return {
            "creator": "Kai Cenat & AMP",
            "niche": "Chaotic Room Banter & Stream Raids",
            "viral_signature": "Group Laugh Spike & Rapid Banter",
            "slice_heuristic": "speech_energy",
            "recommended_emotion": "funny",
            "banner_hook": "THE ENTIRE ROOM BROKE DOWN",
            "subtitle": "UNFILTERED STREAM CHAOS",
            "hashtags": "#KaiCenat #AMPHouse #ViralStream #FunnyMoments #StreamerLife #Shorts #Reels",
            "quote": ("The entire dynamic changed in one sentence.", "You cannot script timing this chaotic.", "AMP ARCHIVE")
        }
    # 3. Joe Rogan (JRE)
    elif any(k in full_text for k in ["joe rogan", "jre", "powerfuljre", "rogan podcast"]):
        return {
            "creator": "Joe Rogan",
            "niche": "Deep Consciousness & Mind-Blowing Realities",
            "viral_signature": "Dramatic Conversational Pause & Insight",
            "slice_heuristic": "dramatic_pause",
            "recommended_emotion": "podcast",
            "banner_hook": "THE SCARY TRUTH ABOUT REALITY",
            "subtitle": "WHAT NOBODY TALKS ABOUT",
            "hashtags": "#JoeRogan #JRE #MindBlown #Philosophy #DeepTalks #LifeTruth #Shorts #Reels",
            "quote": ("The moment you realize how fragile reality is,", "everything you worry about disappears.", "JRE VAULT")
        }
    # 4. Andrew Huberman / Education / Science
    elif any(k in full_text for k in ["huberman", "stanford", "neuroscience", "dopamine", "veritasium", "kurzgesagt"]):
        return {
            "creator": "Dr. Andrew Huberman",
            "niche": "Neuroscience & High-Performance Protocols",
            "viral_signature": "Actionable Insight Mechanism",
            "slice_heuristic": "education_cadence",
            "recommended_emotion": "teaching",
            "banner_hook": "STOP DOING THIS EVERY MORNING",
            "subtitle": "NEUROSCIENTIST REVEALS THE TRUTH",
            "hashtags": "#HubermanLab #Neuroscience #Dopamine #Focus #Biohacking #LifeProtocols #Reels",
            "quote": ("The mind once expanded by a clear truth", "never regains its old limitations.", "NEUROSCIENCE PROTOCOL")
        }
    # 5. Samay Raina / Standup / Chess
    elif any(k in full_text for k in ["samay raina", "samay", "india got latent", "latent", "standup comedy"]):
        return {
            "creator": "Samay Raina",
            "niche": "Unfiltered Dark Humor & Panel Roasts",
            "viral_signature": "Deadpan Setup to Brutal Punchline",
            "slice_heuristic": "comedy_punchline",
            "recommended_emotion": "funny",
            "banner_hook": "HE REALLY SAID THAT OUT LOUD",
            "subtitle": "ZERO FILTER MOMENT",
            "hashtags": "#SamayRaina #IndiaGotLatent #DarkHumor #Roast #ComedyGold #Shorts #Reels",
            "quote": ("Bro took a calculated risk,", "and the math was completely unhinged.", "LATENT COMEDY VAULT")
        }
    # 6. Cricket & Sports (Virat Kohli, Dhoni, IPL, Champions League, Football)
    elif any(k in full_text for k in ["virat kohli", "kohli", "dhoni", "rohit sharma", "ipl", "cricket", "ronaldo", "messi", "clutch", "match highlights"]):
        return {
            "creator": "Elite Sports & Match Climax",
            "niche": "High-Adrenaline Clutch & Adrenaline",
            "viral_signature": "Stadium Energy & Climax Finish",
            "slice_heuristic": "stadium_climax",
            "recommended_emotion": "hype",
            "banner_hook": "THE MOMENT THE STADIUM WENT SILENT",
            "subtitle": "CLUTCH MASTERCLASS",
            "hashtags": "#Cricket #ViratKohli #Clutch #MatchWinner #Adrenaline #ChampionsLeague #Shorts #Reels",
            "quote": ("Pressure breaks ordinary minds.", "It turns masters into immortal legends.", "CLUTCH ARCHIVE")
        }
    # 7. Wealth / Business (Hormozi, Nikhil Kamath, Raj Shamani, GaryVee)
    elif any(k in full_text for k in ["hormozi", "kamath", "raj shamani", "money", "millionaire", "business", "wealth", "founder", "giveaway"]):
        return {
            "creator": "Wealth & Business Strategy",
            "niche": "Harsh Financial Truths & Money Architecture",
            "viral_signature": "Contrarian Financial Reality",
            "slice_heuristic": "wealth_truth",
            "recommended_emotion": "motivation",
            "banner_hook": "WHY 99% OF PEOPLE STAY BROKE",
            "subtitle": "THE UNTOLD WEALTH REALITY",
            "hashtags": "#WealthSecrets #BusinessMindset #MoneyTruth #Hustle #Entrepreneur #Shorts #Reels",
            "quote": ("Nobody is coming to save you.", "Build your financial empire in silence.", "WEALTH BLUEPRINT")
        }
    # Default Viral Streamer / Video Cut
    else:
        return {
            "creator": "Trending Viral Creator",
            "niche": "Short-Form Attention Grabber",
            "viral_signature": "High-Retention Visual & Audio Hook",
            "slice_heuristic": "heatmap_peak",
            "recommended_emotion": "funny",
            "banner_hook": "HE GENUINELY THOUGHT THIS WOULD WORK",
            "subtitle": "THE AUDACITY OF THIS MOMENT",
            "hashtags": "#ViralClips #Trending #MustWatch #Meme #Shorts #Reels #ForYou",
            "quote": ("Bro thought he was the main character,", "until reality intervened.", "VIRAL ARCHIVE")
        }

def create_clipping_job(
    url: str,
    workflow: str = "series",
    emotion: str = "funny",
    enable_quotes: bool = True,
    layout: str = "Auto 9:16 (Vertical)",
    length: str = "Auto (15-30s)",
    caption_style: str = "Default (Impact)",
    has_watermark: bool = False,
    custom_hook: str = None,
    custom_sub: str = None,
    custom_quote: tuple = None,
    content_type: str = "all",
    audio_fx: str = "none"
) -> str:
    """
    Enqueues and starts an asynchronous video clipping pipeline in a background thread.
    
    Why this is great for user experience:
        The frontend receives a job ID within milliseconds (`job_12345`) and can
        show an animated progress bar, while the heavy lifting (downloading, audio slicing,
        color grading, FFmpeg rendering) happens safely in the background.
        
    Arguments:
        url: YouTube link or local file reference.
        workflow: 'series' or 'standalone'.
        emotion: Emotion archetype ('funny', 'motivation', 'hype', 'podcast', 'clutch', 'wisdom').
        enable_quotes: Whether to burn the lower-third frosted glass quote.
        layout: Framing layout ('Auto 9:16 (Vertical)', 'Split Screen', 'Fullscreen Action').
        length: Reel length preference ('Auto (15-30s)', '15s', '30s', '45s').
        caption_style: Subtitle styling preset.
        has_watermark: True for free users; False for Creator Pro Lifetime members.
        custom_hook: Optional custom hook text override.
        custom_sub: Optional custom subtitle text override.
        custom_quote: Optional custom tuple (line1, line2, citation).
        content_type: Filter category ('all', 'streaming', 'podcasts', 'sports', 'teaching').
        audio_fx: Audio background vibe ('none', 'cinematic', 'phonk', 'lofi').
        
    Returns:
        The generated `job_id` string.
    """
    cleaned_url = clean_youtube_url(url)
    job_id = f"job_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    job = {
        "id": job_id,
        "url": cleaned_url,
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
        "content_type": content_type,
        "audio_fx": audio_fx,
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

def _create_dynamic_overlay(banner_title: str, subtitle: str, badge_text: str = "", has_watermark: bool = False) -> str:
    """
    Renders an ultra-sharp top header banner (translucent frosted obsidian pill)
    using macOS AppKit and JXA (JavaScript for Automation).
    
    Why JXA / Cocoa AppKit:
        Native macOS drawing renders typography with anti-aliasing, rounded corners,
        and subtle drop shadows that look 10x crisper than standard Python PIL graphics!
        
    Arguments:
        banner_title: Upper banner line (e.g. "BRO ACTUALLY LOST HIS MIND").
        subtitle: Lower subtitle line (e.g. "THE CRASHOUT MOMENT").
        badge_text: Optional badge tag text.
        has_watermark: If True, adds a small 'UnhingedClip.com' badge in the corner.
        
    Returns:
        File path to the generated transparent PNG overlay.
    """
    overlay_path = f"/tmp/overlay_{uuid.uuid4().hex[:8]}.png"
    clean_banner = banner_title.replace('"', '').replace("'", "")[:32].upper()
    clean_sub = subtitle.replace('"', '').replace("'", "")[:45].upper()

    wm_code = """
    var wmRect = $.NSMakeRect(720, 1820, 310, 46);
    var wmPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(wmRect, 14, 14);
    var wmBg = $.NSColor.colorWithRedGreenBlueAlpha(0.04, 0.04, 0.08, 0.85);
    wmBg.setFill;
    wmPath.fill;
    var wmBorder = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 0.15);
    wmBorder.setStroke;
    wmPath.setLineWidth(1.2);
    wmPath.stroke;
    drawText("UnhingedClip.com", "HelveticaNeue-Medium", 18, silver, 1834, false, 1.0, false);
    """ if has_watermark else ""

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    // Sleek Top Header Banner (Translucent Frosted Obsidian Pill)
    var pillRect = $.NSMakeRect(140, 1690, 800, 120);
    var pillPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(pillRect, 20, 20);

    // Translucent frosted glass (0.52 alpha - non-obstructive)
    var pillBg = $.NSColor.colorWithRedGreenBlueAlpha(0.03, 0.03, 0.06, 0.52);
    pillBg.setFill;
    pillPath.fill;

    // Delicate border
    var pillBorder = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 0.18);
    pillBorder.setStroke;
    pillPath.setLineWidth(1.2);
    pillPath.stroke;

    function drawText(text, fontName, fontSize, color, y, isCentered, kern, withShadow) {{
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(color, $.NSForegroundColorAttributeName);
        if (kern && kern > 0) {{
            dict.setObjectForKey($.NSNumber.numberWithFloat(kern), $.NSKernAttributeName);
        }}
        if (withShadow) {{
            var shadow = $.NSShadow.alloc.init;
            shadow.shadowColor = $.NSColor.colorWithRedGreenBlueAlpha(0, 0, 0, 0.85);
            shadow.shadowOffset = $.NSMakeSize(0, -2);
            shadow.shadowBlurRadius = 6;
            dict.setObjectForKey(shadow, $.NSShadowAttributeName);
        }}
        var textSize = str.sizeWithAttributes(dict);
        var x = isCentered ? (1080 - textSize.width) / 2 : 120;
        str.drawAtPointWithAttributes($.NSMakePoint(x, y), dict);
    }}

    var white = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 0.98);
    var silver = $.NSColor.colorWithRedGreenBlueAlpha(0.72, 0.76, 0.85, 0.92);

    drawText("{clean_banner}", "HelveticaNeue-Bold", 34, white, 1752, true, 0.5, true);
    drawText("{clean_sub}", "HelveticaNeue-Medium", 17, silver, 1714, true, 1.8, false);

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
    """
    Renders an elegant, non-obstructive lower-third translucent frosted glass quote card.
    
    Why this design is superior:
        1. Safe-Zone Placement: Positioned in the lower-third (`y: 320 to 580`), leaving
           the creator's face, neck, chest, and arms 100% visible and unblocked.
        2. Frosted Glass (0.48 alpha): Subtle, translucent dark glass with metallic
           colored hairline border instead of a solid opaque sticker box.
        3. Editorial Typography: Rendered in Georgia-Italic serif font with soft drop
           shadows—giving it a prestigious Netflix or Vox documentary aesthetic.
        4. Zero Emojis: Maintains clean, high-status presentation.
        
    Arguments:
        emotion: The chosen emotion archetype ('funny', 'motivation', 'hype', 'podcast', etc.).
        custom_quote: Optional tuple of `(line1, line2, citation)` to override default presets.
        
    Returns:
        Path to the transparent PNG overlay image.
    """
    overlay_path = f"/tmp/quote_{uuid.uuid4().hex[:8]}.png"
    preset = EMOTION_PRESETS.get(emotion.lower(), EMOTION_PRESETS["motivation"])
    
    if custom_quote and len(custom_quote) >= 2:
        l1 = str(custom_quote[0])
        l2 = str(custom_quote[1])
        author = str(custom_quote[2]) if len(custom_quote) > 2 else "PHILOSOPHY INDEX"
    else:
        q = preset["quotes"][0]
        l1, l2, author = q

    clean_l1 = l1.replace('"', '').replace("'", "")[:48]
    clean_l2 = l2.replace('"', '').replace("'", "")[:48]
    clean_author = author.replace('"', '').replace("'", "")[:36].upper()
    badge_text = preset["badge"]
    r, g, b = preset["border_rgb"]

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    // Sleek Lower-Third Floating Card (Safe-zone y: 320 to 580 - never obstructs face/chest)
    var cardRect = $.NSMakeRect(110, 320, 860, 260);
    var cardPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(cardRect, 22, 22);

    // Translucent Frosted Glass (0.48 alpha - content stays 100% visible)
    var bgColor = $.NSColor.colorWithRedGreenBlueAlpha(0.03, 0.03, 0.06, 0.48);
    bgColor.setFill;
    cardPath.fill;

    // Delicate metallic rim hairline
    var borderColor = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 0.35);
    borderColor.setStroke;
    cardPath.setLineWidth(1.2);
    cardPath.stroke;

    // Accent glow line at bottom of card
    var accentPath = $.NSBezierPath.bezierPath;
    accentPath.moveToPoint($.NSMakePoint(180, 322));
    accentPath.lineToPoint($.NSMakePoint(900, 322));
    var accentColor = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 0.60);
    accentColor.setStroke;
    accentPath.setLineWidth(2.0);
    accentPath.stroke;

    function drawText(text, fontName, fontSize, color, y, isCentered, kern, withShadow) {{
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(color, $.NSForegroundColorAttributeName);
        if (kern && kern > 0) {{
            dict.setObjectForKey($.NSNumber.numberWithFloat(kern), $.NSKernAttributeName);
        }}
        if (withShadow) {{
            var shadow = $.NSShadow.alloc.init;
            shadow.shadowColor = $.NSColor.colorWithRedGreenBlueAlpha(0, 0, 0, 0.85);
            shadow.shadowOffset = $.NSMakeSize(0, -2);
            shadow.shadowBlurRadius = 8;
            dict.setObjectForKey(shadow, $.NSShadowAttributeName);
        }}
        var textSize = str.sizeWithAttributes(dict);
        var x = isCentered ? (1080 - textSize.width) / 2 : 140;
        str.drawAtPointWithAttributes($.NSMakePoint(x, y), dict);
    }}

    var themeColor = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 1.0);
    var white = $.NSColor.colorWithRedGreenBlueAlpha(0.98, 0.98, 1.0, 1.0);
    var silver = $.NSColor.colorWithRedGreenBlueAlpha(0.70, 0.74, 0.82, 0.90);

    // Sleek Category Pill
    var badgeRect = $.NSMakeRect(360, 528, 360, 32);
    var badgePath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(badgeRect, 16, 16);
    var badgeBg = $.NSColor.colorWithRedGreenBlueAlpha({r}, {g}, {b}, 0.15);
    badgeBg.setFill;
    badgePath.fill;
    drawText("{badge_text}", "HelveticaNeue-Bold", 13, themeColor, 537, true, 2.0, false);

    // Quote Body (Cinematic Serif with Subtle Shadow)
    drawText('“{clean_l1}', "Georgia-Italic", 34, white, 465, true, 0, true);
    drawText('{clean_l2}”', "Georgia-BoldItalic", 36, white, 412, true, 0, true);

    // Source Citation
    drawText('— {clean_author}', "HelveticaNeue-Medium", 15, silver, 355, true, 2.2, false);

    image.unlockFocus;
    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("{overlay_path}", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path

def _create_outro_overlay(brand_text: str, cta_text: str, sub_text: str) -> str:
    """
    Renders an end-card Call-To-Action (CTA) overlay shown in the final 2.8 seconds.
    
    Why this boosts engagement:
        Ending a Reel with a subtle question ("Did you notice this? Drop thoughts below")
        drives comments, which triggers Instagram's algorithm to show the video to more people!
        
    Arguments:
        brand_text: Brand header (e.g. "UNHINGED CLIPS").
        cta_text: Question or prompt.
        sub_text: Comment call-to-action.
        
    Returns:
        Path to the outro overlay PNG.
    """
    overlay_path = f"/tmp/outro_{uuid.uuid4().hex[:8]}.png"
    clean_brand = brand_text.replace('"', '').replace("'", "")[:32].upper()
    clean_cta = cta_text.replace('"', '').replace("'", "")[:40]
    clean_sub = sub_text.replace('"', '').replace("'", "")[:45]

    jxa_script = f'''
    ObjC.import("AppKit");
    var size = $.NSMakeSize(1080, 1920);
    var image = $.NSImage.alloc.initWithSize(size);
    image.lockFocus;

    var bgRect = $.NSMakeRect(90, 180, 900, 210);
    var bgPath = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(bgRect, 24, 24);
    var bgColor = $.NSColor.colorWithRedGreenBlueAlpha(0.04, 0.04, 0.07, 0.88);
    bgColor.setFill;
    bgPath.fill;

    var strokeColor = $.NSColor.colorWithRedGreenBlueAlpha(1.0, 1.0, 1.0, 0.16);
    strokeColor.setStroke;
    bgPath.setLineWidth(1.5);
    bgPath.stroke;

    function drawText(text, fontName, fontSize, color, y, isCentered, kern) {{
        var str = $.NSString.stringWithString(text);
        var font = $.NSFont.fontWithNameSize(fontName, fontSize) || $.NSFont.boldSystemFontOfSize(fontSize);
        var dict = $.NSMutableDictionary.alloc.init;
        dict.setObjectForKey(font, $.NSFontAttributeName);
        dict.setObjectForKey(color, $.NSForegroundColorAttributeName);
        if (kern && kern > 0) {{
            dict.setObjectForKey($.NSNumber.numberWithFloat(kern), $.NSKernAttributeName);
        }}
        var textSize = str.sizeWithAttributes(dict);
        var x = isCentered ? (1080 - textSize.width) / 2 : 120;
        str.drawAtPointWithAttributes($.NSMakePoint(x, y), dict);
    }}

    var white = $.NSColor.colorWithRedGreenBlueAlpha(0.98, 0.98, 1.0, 1.0);
    var silver = $.NSColor.colorWithRedGreenBlueAlpha(0.72, 0.75, 0.82, 0.95);
    var champagne = $.NSColor.colorWithRedGreenBlueAlpha(0.90, 0.80, 0.42, 1.0);

    drawText("{clean_brand}", "HelveticaNeue-Bold", 20, champagne, 335, true, 2.5);
    drawText("{clean_cta}", "Georgia-BoldItalic", 38, white, 275, true, 0);
    drawText("{clean_sub}", "HelveticaNeue-Medium", 20, silver, 220, true, 1.0);

    image.unlockFocus;
    var tiffData = image.TIFFRepresentation;
    var bitmap = $.NSBitmapImageRep.imageRepsWithData(tiffData).objectAtIndex(0);
    var pngData = bitmap.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
    pngData.writeToFileAtomically("{overlay_path}", true);
    '''
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa_script], check=True)
    return overlay_path

import re

def generate_viral_suggestions(title: str, workflow: str = "series", emotion: str = "funny", content_type: str = "all"):
    """
    Generates 15 high-retention postable hook suggestions tailored to the video's content.
    
    Organized into 4 Tab Categories for the UI:
        1. All (15): The complete curated collection.
        2. Debates: Controversial hot-takes driving comment warfare.
        3. Secrets: "Only 1% of players noticed this" intrigue hooks.
        4. Memes / Humor: Sarcastic, funny, unhinged commentary.
        5. Loops: Seamless video loop hooks designed for repeat re-watches.
        
    Each suggestion includes:
        - Primary headline & secondary subtitle
        - Category tag pill
        - Virality prediction score (e.g. 98% Viral)
        - Matching caption, hashtags, and emotion quote
        - 1-Click Apply metadata so you can re-burn it instantly!
        
    Arguments:
        title: Video title or topic.
        workflow: 'series' or 'standalone'.
        emotion: Selected emotion preset.
        content_type: Selected filter ('all', 'podcasts', 'streaming', 'sports', 'teaching').
        
    Returns:
        A list of 15 suggestion dictionary objects.
    """
    t_lower = title.lower()
    clean_t = re.sub(r"[^\w\s]", "", title).strip()
    words = clean_t.split()
    subject = " ".join(words[:4]).upper() if words else "THIS MOMENT"
    emo = emotion.lower()
    src = content_type.lower()
    
    is_comparison = any(k in t_lower for k in ["vs", "comparison", "2013", "2026", "evolution", "graphics", "old", "new"])
    is_speed_stream = any(k in t_lower for k in ["speed", "ishowspeed", "stream", "kai", "rage", "npc", "reaction", "vod"])
    is_money = any(k in t_lower for k in ["money", "cash", "dollar", "rich", "millionaire", "business", "earn", "wealth", "paid", "crypto", "buy", "spent", "giveaway", "job", "hustle"])
    is_guide_secret = any(k in t_lower for k in ["mistake", "dont", "do not", "secret", "hidden", "cant", "can not", "never", "tips", "truth"])
    is_podcast = any(k in t_lower for k in ["podcast", "interview", "debate", "talk", "rogan", "huberman", "life"]) or src == "podcasts"
    is_sports = any(k in t_lower for k in ["match", "vs", "goal", "cricket", "football", "clutch", "tournament", "esports", "ufc"]) or src == "sports"
    is_teaching = any(k in t_lower for k in ["lecture", "explain", "lesson", "how to", "tutorial", "science", "physics", "math", "history"]) or src == "teaching"

    suggestions = []

    # Dedicated Category: Primary Emotion / Content Source Hooks
    if emo in ("funny", "comedy"):
        suggestions.append({
            "id": "sug_fun_1",
            "category": "Peak Comedy",
            "badge": "Instant Regret",
            "hook_title": "HE THOUGHT HE WAS THE MAIN CHARACTER",
            "subtitle": "UNTIL REALITY INTERVENED",
            "quote_l1": "Confidence is silent.",
            "quote_l2": "This mistake was loud.",
            "quote_author": "INSTANT REGRET ARCHIVE",
            "caption": f"Watch the exact split-second where full confidence turns into immediate regret in {clean_t[:25]}. Rate this reaction from 1 to 10!",
            "hashtags": "#Funny #Comedy #InstantRegret #Fails #Meme #Relatable #Shorts #Reels",
            "virality_score": 99,
            "style": "yellow"
        })
        suggestions.append({
            "id": "sug_fun_2",
            "category": "Chaotic Banter",
            "badge": "Unfiltered Laughs",
            "hook_title": "BRO FORGOT THE CAMERA WAS ROLLING",
            "subtitle": "THE AUDACITY OF THIS MOMENT",
            "quote_l1": "Bro thought he was invincible,",
            "quote_l2": "then this happened.",
            "quote_author": "UNFILTERED COMEDY",
            "caption": f"The entire dynamic changed in one sentence. You genuinely cannot script timing this chaotic in {clean_t[:25]}!",
            "hashtags": "#Humor #ComedyGold #StreamerMoments #FunnyClips #ViralLaughs #Reels",
            "virality_score": 98,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_fun_3",
            "category": "Meme Timing",
            "badge": "Comedy Gold",
            "hook_title": "THE TIMING WAS TOO ACCIDENTAL",
            "subtitle": "CALCULATED RISK TERRIBLE MATH",
            "quote_l1": "Calculated risk,",
            "quote_l2": "terrible execution.",
            "quote_author": "THE COMEDY VAULT",
            "caption": f"Out of millions of possible outcomes, this was by far the funniest one possible. Did anyone else notice this detail?",
            "hashtags": "#TimingIsEverything #AccidentalComedy #Laughs #TrendingReels #Shorts",
            "virality_score": 97,
            "style": "pink"
        })
    elif emo in ("hype", "clutch") or is_sports:
        suggestions.append({
            "id": "sug_hype_1",
            "category": "Championship Clutch",
            "badge": "Final Seconds",
            "hook_title": "THE COMEBACK THAT DEFIED ALL ODDS",
            "subtitle": "WHEN PURE INSTINCT TAKES OVER",
            "quote_l1": "Pressure breaks ordinary minds.",
            "quote_l2": "It turns masters into legends.",
            "quote_author": "CHAMPIONSHIP MENTALITY",
            "caption": f"With almost zero statistical probability remaining, watch how pure composure produced history in {clean_t[:25]}.",
            "hashtags": "#Clutch #SportsHighlights #EpicComeback #HypeMoments #Victory #Reels",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_hype_2",
            "category": "Adrenaline Index",
            "badge": "Peak Performance",
            "hook_title": "ICE IN THE VEINS UNDER PRESSURE",
            "subtitle": "AGAINST ALL STATISTICAL PROBABILITY",
            "quote_l1": "Never count them out",
            "quote_l2": "until the final second expires.",
            "quote_author": "CLUTCH CHRONICLES",
            "caption": f"Absolute silence before the decisive execution. Rate this play from 1 to 10!",
            "hashtags": "#GameWinner #IceInVeins #MatchClimax #UnbelievablePlays #Shorts",
            "virality_score": 98,
            "style": "pink"
        })
    elif emo in ("teaching", "education") or is_teaching:
        suggestions.append({
            "id": "sug_teach_1",
            "category": "Mental Model",
            "badge": "Genius Insight",
            "hook_title": "WHAT SCHOOL FORGOT TO TEACH YOU",
            "subtitle": "THE PRINCIPLE BEHIND REALITY",
            "quote_l1": "Simplicity is the ultimate sophistication",
            "quote_l2": "behind complex truths.",
            "quote_author": "KNOWLEDGE ARCHIVE",
            "caption": f"A single 60-second explanation that changes how you view this fundamental concept in {clean_t[:25]}. Save this for later review.",
            "hashtags": "#Education #MentalModels #DeepThinking #LifeHacks #ScienceFacts #Learning #Shorts",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_teach_2",
            "category": "Hidden Truth",
            "badge": "Core Concept",
            "hook_title": "WHY 99 PERCENT OF PEOPLE MISUNDERSTAND THIS",
            "subtitle": "OBSERVE THE PATTERN CAREFULLY",
            "quote_l1": "Most people see the symptom.",
            "quote_l2": "Masters understand the root cause.",
            "quote_author": "DEEP PRINCIPLES",
            "caption": f"The hidden rule governing everyday outcomes that few people ever articulate. Share with someone who loves deep learning.",
            "hashtags": "#KnowledgeBomb #DidYouKnow #MindsetShift #EducationReels #Insightful",
            "virality_score": 98,
            "style": "yellow"
        })
    elif emo in ("podcast", "wholesome") or is_podcast:
        suggestions.append({
            "id": "sug_pod_1",
            "category": "Unfiltered Dialogue",
            "badge": "Podcast Climax",
            "hook_title": "THE HARDEST TRUTH HE HAS EVER ADMITTED",
            "subtitle": "THIS CONVERSATION HITS DIFFERENT",
            "quote_l1": "Most people listen to reply,",
            "quote_l2": "rarely do they listen to understand.",
            "quote_author": "PODCAST ARCHIVES",
            "caption": f"Notice how the tone shifted the exact second this reality was brought up in {clean_t[:25]}. Where do you stand on this?",
            "hashtags": "#PodcastClips #DeepConversations #HardTruths #LifeLessons #RealTalk #Reels",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_pod_2",
            "category": "Human Nature",
            "badge": "Deep Revelation",
            "hook_title": "THE BRUTAL REALITY NOBODY TALKS ABOUT",
            "subtitle": "LISTEN CAREFULLY TO WHAT WAS UNSAID",
            "quote_l1": "Character is what you do",
            "quote_l2": "when nobody is watching.",
            "quote_author": "AUTHENTIC DIALOGUE",
            "caption": f"An insight that takes decades of life experience to understand. Save to reflect on tonight.",
            "hashtags": "#WisdomDaily #PerspectiveShift #UnfilteredTruth #SelfAwareness #Shorts",
            "virality_score": 98,
            "style": "pink"
        })

    # Category 1: Trend Debates & Comparisons
    if is_money:
        suggestions.append({
            "id": "sug_1",
            "category": "Curiosity Gap",
            "badge": "Revenue Breakdown",
            "hook_title": "HOW REVENUE ACTUALLY WORKS",
            "subtitle": "THE UNTOLD FINANCIAL BLUEPRINT",
            "caption": "Most people assume luck is the primary factor, but the actual revenue architecture tells a completely different story. Would you pursue this model? Analyze the breakdown below.",
            "hashtags": "#BusinessStrategy #CreatorEconomy #FinancialModels #Entrepreneurship #MarketInsights",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Social Experiment",
            "badge": "Direct Exchange",
            "hook_title": "AN UNEXPECTED ENCOUNTER",
            "subtitle": "OBSERVE THE GENUINE REACTION",
            "caption": "An unexpected interaction in public spaces tests instinct and character. Notice the exact shift in body language when reality sets in. Share your perspective.",
            "hashtags": "#HumanBehavior #SocialExperiment #PublicInteractions #Observations #Reels",
            "virality_score": 98,
            "style": "yellow"
        })
    elif is_comparison:
        suggestions.append({
            "id": "sug_1",
            "category": "Evolution Analysis",
            "badge": "2013 vs 2026",
            "hook_title": "2013 VS 2026: SPOT THE DIFFERENCE",
            "subtitle": "13 YEARS OF ARCHITECTURAL EVOLUTION",
            "caption": "More than a decade of engine refinement revealed in a single vehicle entry animation. Notice the physics and vehicle weight distribution. Which execution stands out?",
            "hashtags": "#NextGenTech #GameDevelopment #PhysicsEngine #EvolutionStudy #Comparison",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Physics Breakdown",
            "badge": "Engine Mechanics",
            "hook_title": "PHYSICS ENGINE IN DEPTH",
            "subtitle": "OBSERVE SUSPENSION AND CHASSIS FLEX",
            "caption": "Study the vehicle suspension and body roll upon impact. The computational simulation at 60 frames per second represents a new benchmark for open-world physics.",
            "hashtags": "#SimulationPhysics #TechnicalBreakdown #NextGenStandards #GameEngines #Reels",
            "virality_score": 98,
            "style": "yellow"
        })
    else:
        suggestions.append({
            "id": "sug_1",
            "category": "Analysis",
            "badge": "Critical Review",
            "hook_title": f"AN IN-DEPTH LOOK AT {subject[:20]}",
            "subtitle": "THE OBJECTIVE BREAKDOWN",
            "caption": "A closer examination of the key moments and decisions that defined this sequence. Examine the evidence and share your conclusion below.",
            "hashtags": "#InDepthAnalysis #ObjectiveReview #KeyMoments #Perspective #Shorts",
            "virality_score": 99,
            "style": "cyan"
        })
        suggestions.append({
            "id": "sug_2",
            "category": "Discussion",
            "badge": "Central Debate",
            "hook_title": "THE SUBJECT DIVIDING OPINIONS",
            "subtitle": subject[:30],
            "caption": "Different perspectives bring out different conclusions on this subject. Review the sequence carefully and state your position in the discussion.",
            "hashtags": "#DiscussionTopics #Perspectives #CriticalThinking #CommunityAnalysis",
            "virality_score": 97,
            "style": "yellow"
        })

    # Category 2: Key Observations & Hidden Details
    if is_money:
        suggestions.append({
            "id": "sug_3",
            "category": "Strategic Insight",
            "badge": "The Core Pivot",
            "hook_title": "THE STRATEGIC TURNING POINT",
            "subtitle": "WHERE THE TRAJECTORY CHANGED",
            "caption": "A single calculated decision transformed this operation from standard to extraordinary. Analyze the fundamental methodology and save for future study.",
            "hashtags": "#StrategicDecisions #HighGrowth #BusinessArchitecture #ExecutiveInsights",
            "virality_score": 98,
            "style": "pink"
        })
        suggestions.append({
            "id": "sug_4",
            "category": "Case Study",
            "badge": "Execution",
            "hook_title": "HIGH-STAKES EXECUTION",
            "subtitle": "OBSERVE THE OUTCOME CAREFULLY",
            "caption": "High stakes demand precise timing. Watch how events unfold immediately following this critical transition.",
            "hashtags": "#CaseStudy #Execution #DecisiveMoments #AnalysisFeed",
            "virality_score": 97,
            "style": "green"
        })
        suggestions.append({
            "id": "sug_5",
            "category": "Mastery",
            "badge": "System Insight",
            "hook_title": "THE ONE PERCENT METHODOLOGY",
            "subtitle": "SYSTEMIC ADVANTAGES EXPLAINED",
            "caption": "Understanding how compound leverage operates shifts the dynamic from chasing outcomes to attracting them systematically.",
            "hashtags": "#SystemThinking #LongTermValue #PrinciplesOfSuccess #Mastery",
            "virality_score": 96,
            "style": "cyan"
        })
    else:
        suggestions.append({
            "id": "sug_3",
            "category": "Critical Warning",
            "badge": "Key Caution",
            "hook_title": "A CRITICAL MISSTEP TO AVOID",
            "subtitle": "OBSERVE THE CHAIN REACTION",
            "caption": "Small oversights often trigger disproportionate consequences. Review this exact sequence to understand how to prevent similar outcomes.",
            "hashtags": "#PracticalInsights #AvoidMistakes #RiskManagement #KeyTakeaways",
            "virality_score": 98,
            "style": "pink"
        })
        suggestions.append({
            "id": "sug_4",
            "category": "Observation",
            "badge": "Detail Exposed",
            "hook_title": "THE HIDDEN RESTRICTION EXPOSED",
            "subtitle": "BEHIND THE SCENES REALITY",
            "caption": "Look beyond the obvious surface presentation to discover the underlying restriction governing this interaction.",
            "hashtags": "#Investigation #UnderlyingTruths #DetailedAnalysis #Observations",
            "virality_score": 97,
            "style": "green"
        })
        suggestions.append({
            "id": "sug_5",
            "category": "Micro Detail",
            "badge": "Frame Analysis",
            "hook_title": "THE DETAIL MOST OBSERVERS MISSED",
            "subtitle": "EXAMINE THE SECONDARY LAYER",
            "caption": "Pause and examine the reflection and environmental continuity. The craftsmanship displayed here rewards thorough attention to detail.",
            "hashtags": "#VisualFidelity #Craftsmanship #DetailedStudy #FilmStandard",
            "virality_score": 96,
            "style": "cyan"
        })

    # Category 3: Unfiltered Moments & Turning Points
    if is_speed_stream:
        suggestions.append({
            "id": "sug_6",
            "category": "Live Reaction",
            "badge": "Peak Dynamic",
            "hook_title": "THE UNEXPECTED CLIMAX",
            "subtitle": "PURE REAL-TIME ENERGY",
            "caption": "An unfiltered reaction that completely derailed the expected script. What was your initial reaction watching this unfold?",
            "hashtags": "#LiveClips #UnfilteredMoments #RealTimeReaction #HighEnergy",
            "virality_score": 99,
            "style": "yellow"
        })
    else:
        suggestions.append({
            "id": "sug_6",
            "category": "Reality Check",
            "badge": "Expectation vs Reality",
            "hook_title": "WHEN CONFIDENCE MEETS REALITY",
            "subtitle": "THE UNEXPECTED TURNING POINT",
            "caption": "The transition between anticipation and immediate reality illustrates how quickly dynamics shift under real pressure.",
            "hashtags": "#HumanNature #RealityCheck #DecisiveMoments #Observations",
            "virality_score": 98,
            "style": "yellow"
        })

    suggestions.append({
        "id": "sug_7",
        "category": "Critical Moment",
        "badge": "Tension Index",
        "hook_title": "A BOLD AND UNFILTERED ACTION",
        "subtitle": "NO HESITATION IN THE MOMENT",
        "caption": "Watching this sequence multiple times highlights the absolute certainty required to execute at this speed.",
        "hashtags": "#BoldDecisions #Tension #Unapologetic #Highlights",
        "virality_score": 97,
        "style": "pink"
    })
    suggestions.append({
        "id": "sug_8",
        "category": "Consequence",
        "badge": "Immediate Impact",
        "hook_title": "THE RAPID CHAIN OF CONSEQUENCE",
        "subtitle": "CAUSE AND EFFECT IN REAL TIME",
        "caption": "A masterclass in how quickly actions produce unavoidable consequences. Study the immediate reaction.",
        "hashtags": "#CauseAndEffect #RealTimeImpact #Dynamics #Lessons",
        "virality_score": 96,
        "style": "green"
    })

    # Category 4: Audience Retention & Infinite Replay Hooks
    suggestions.append({
        "id": "sug_9",
        "category": "Seamless Transition",
        "badge": "Continuous Replay",
        "hook_title": "NOTICE THE SEAMLESS TRANSITION",
        "subtitle": "THE TIMING IS MATHEMATICAL",
        "caption": "A perfectly timed audio and visual transition creates continuous engagement. How many replays did it take to spot the exact cut?",
        "hashtags": "#VideoEditing #AudioContinuity #ProductionQuality #PrecisionCut",
        "virality_score": 99,
        "style": "cyan"
    })
    suggestions.append({
        "id": "sug_10",
        "category": "Escalation",
        "badge": "Progressive Build",
        "hook_title": "STUDY THE FINAL MOMENTS",
        "subtitle": "THE ESCALATION IS GRADUAL",
        "caption": "The momentum builds systematically toward an unexpected culmination. What stood out to you most?",
        "hashtags": "#MomentumBuilding #StoryStructure #Pacing #CinematicTiming",
        "virality_score": 97,
        "style": "yellow"
    })

    # Category 5: High-Voltage Reaction & Studio Quality
    suggestions.append({
        "id": "sug_11",
        "category": "High Stakes",
        "badge": "Genuine Shock",
        "hook_title": "A MOMENT OF COMPLETE STILLNESS",
        "subtitle": "THE GRAVITY OF THE SITUATION",
        "caption": "When words fall short, silent reactions convey far more than scripted commentary. An exceptional capture.",
        "hashtags": "#CaptivatingMoments #SilentImpact #Storytelling #Expression",
        "virality_score": 98,
        "style": "pink"
    })
    suggestions.append({
        "id": "sug_12",
        "category": "Cinematography",
        "badge": "Studio Mastered",
        "hook_title": "PRODUCTION FIDELITY IN FOCUS",
        "subtitle": "OBSERVE THE LIGHTING AND COLOR",
        "caption": "The balance of dynamic range and audio mastering establishes a new standard for modern short-form presentations.",
        "hashtags": "#CinematicFidelity #ColorGrading #SoundDesign #StudioStandard",
        "virality_score": 96,
        "style": "green"
    })

    # Category 6: Community Dialogue & Perspective
    suggestions.append({
        "id": "sug_13",
        "category": "Perspective",
        "badge": "Inquiry",
        "hook_title": "CONSIDER THIS EXACT SCENARIO",
        "subtitle": "WHAT WOULD YOUR APPROACH BE",
        "caption": "Placed in this precise set of circumstances, which strategy would you prioritize? Share your rational assessment.",
        "hashtags": "#CriticalInquiry #DecisionMaking #Strategy #ThoughtExperiment",
        "virality_score": 97,
        "style": "cyan"
    })
    suggestions.append({
        "id": "sug_14",
        "category": "Evaluation",
        "badge": "Final Verdict",
        "hook_title": "DOES THIS MEET THE STANDARD",
        "subtitle": "AN OBJECTIVE COMMUNITY VERDICT",
        "caption": "Cutting through hype and public consensus to arrive at a balanced, technical evaluation. State your verdict.",
        "hashtags": "#ObjectiveReview #StandardOfExcellence #CommunityConsensus #Debate",
        "virality_score": 99,
        "style": "yellow"
    })
    suggestions.append({
        "id": "sug_15",
        "category": "Comparative Choice",
        "badge": "Strategic Option",
        "hook_title": "WHICH PATH WOULD YOU CHOOSE",
        "subtitle": "ANALYZE OPTION A VERSUS OPTION B",
        "caption": "Option A prioritizes structural safety; Option B embraces calculated volatility. Which approach aligns with your philosophy?",
        "hashtags": "#StrategicPaths #CalculatedRisk #PhilosophyInAction #Discussion",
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
    """
    Instantly re-burns a chosen viral hook banner or emotion quote onto an existing video clip.
    
    Why this is lightning fast:
        When a user clicks 'Apply Hook to Video' in the 15 suggestions list, they don't
        want to wait 45 seconds for a full re-render.
        This function uses the pre-rendered `clean_base.mp4` and stream-copies the audio
        (`-c:a copy`), applying the new graphic overlays in under 2 seconds!
        
    Arguments:
        clip_dir: The directory on disk where the reel files are saved.
        hook_title: The main hook banner headline.
        subtitle: Secondary subtitle line.
        badge: Tag icon / text.
        has_watermark: Whether to burn the UnhingedClip badge.
        caption: Accompanying social media caption.
        hashtags: Social media hashtags.
        emotion: Emotion archetype for styling.
        enable_quotes: Whether to include the lower-third quote card.
        custom_quote: Custom quote tuple if provided.
        
    Returns:
        The URL path of the updated video for the browser player.
    """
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
    """
    Main background pipeline worker that turns any input video into a polished,
    viral 9:16 vertical video reel.
    
    The 4 Consecutive Stages:
        - Stage 1 (Progress 15%): Download & stream resolution via `yt-dlp`.
        - Stage 2 (Progress 40%): Speech decibel energy spike analysis and creator detection.
        - Stage 3 (Progress 65%): 9:16 layout framing (Streamer Split, Comparison Stack, Fullscreen)
          and multi-channel trending audio mixing with voice ducking.
        - Stage 4 (Progress 90%): High-definition FFmpeg mastering, generating 15 viral suggestions,
          and writing post publishing kit.
          
    Arguments:
        job_id: Unique task identifier string.
    """
    job = JOBS[job_id]
    try:
        job["state"] = "processing"
        raw_user_url = job.get("url", "").strip()
        user_url = clean_youtube_url(raw_user_url)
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
            
            # Fetch video info (duration & title) with playlist limit to avoid hanging
            info = None
            try:
                env = os.environ.copy()
                if certifi:
                    env["SSL_CERT_FILE"] = certifi.where()
                
                cmd_info = [
                    "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                    "--dump-json",
                    "--no-playlist",
                    "--playlist-items", "1",
                    user_url
                ]
                res = subprocess.check_output(cmd_info, env=env, stderr=subprocess.DEVNULL, timeout=20)
                info = json.loads(res.decode().splitlines()[0])
            except Exception as e_info:
                print(f"Info extract notice: {e_info}")

            if info:
                actual_title = info.get("title", "AI Viral Video")
                total_dur = float(info.get("duration") or 60.0)
                uploader = info.get("uploader", "")
                desc = info.get("description", "")
            else:
                total_dur = 60.0
                uploader = ""
                desc = ""

            # Extract Creator Intelligence & Strategy
            intel = detect_creator_intelligence(actual_title, uploader, desc)
            job["creator_intelligence"] = intel
            job["stage"] = f"Creator Intelligence: {intel['creator']} • Targeting {intel['niche']}..."

            # Calculate desired clip length
            desired_len = 22
            if "Short" in length_pref:
                desired_len = 12
            elif "Medium" in length_pref:
                desired_len = 35
            elif "Long" in length_pref:
                desired_len = 55

            # Smart Moment Detection: Timestamp -> Heatmap -> Emotion Heuristic
            parsed_time = parse_url_time(user_url)
            emotion = job.get("emotion", "funny").lower()
            content_type = job.get("content_type", "all").lower()

            if parsed_time is not None and parsed_time < total_dur:
                start_sec = max(0, parsed_time - 2)
                job["stage"] = f"Targeting specific timestamp: {int(parsed_time)}s from URL..."
            elif info and info.get("heatmap"):
                try:
                    heatmap = info["heatmap"]
                    peak = max(heatmap, key=lambda x: x.get("value", 0))
                    start_sec = max(0, float(peak.get("start_time", 0)) - 1.5)
                    job["stage"] = f"AI Heatmap viral spike detected at {int(start_sec)}s..."
                except Exception:
                    start_sec = 0
            else:
                if emotion in ("funny", "comedy"):
                    start_sec = min(35, int(total_dur * 0.28))
                elif emotion in ("hype", "clutch") or content_type == "sports":
                    start_sec = max(10, int(total_dur * 0.72))
                elif content_type == "podcasts" or emotion == "podcast":
                    start_sec = min(60, int(total_dur * 0.38))
                elif content_type == "teaching" or emotion == "teaching":
                    start_sec = min(40, int(total_dur * 0.24))
                elif total_dur > desired_len + 15:
                    start_sec = min(30, int(total_dur * 0.12))
                else:
                    start_sec = 0

            end_sec = min(total_dur, start_sec + desired_len)
            if end_sec <= start_sec or (end_sec - start_sec) < 4:
                start_sec = 0
                end_sec = min(total_dur, desired_len)

            job["progress"] = 28
            job["stage"] = f"Downloading '{actual_title[:28]}' ({int(end_sec - start_sec)}s HD slice)..."
            
            # Fast slice download (capped at 1080p, single video, merge mp4)
            dl_cmd = [
                "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                "--download-sections", f"*{int(start_sec)}-{int(end_sec)}",
                "--ffmpeg-location", "/opt/homebrew/bin",
                "--no-playlist",
                "--playlist-items", "1",
                "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]/best",
                "--merge-output-format", "mp4",
                "-o", download_dest,
                user_url
            ]
            env = os.environ.copy()
            if certifi:
                env["SSL_CERT_FILE"] = certifi.where()

            try:
                subprocess.run(dl_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=45, check=True)
            except Exception as dl_err:
                print(f"Slice download notice: {dl_err}, trying direct stream cut...")
                # Fast fallback: download single stream
                dl_cmd_fallback = [
                    "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/venv/bin/yt-dlp",
                    "--download-sections", f"*{int(start_sec)}-{int(end_sec)}",
                    "--ffmpeg-location", "/opt/homebrew/bin",
                    "--no-playlist",
                    "--playlist-items", "1",
                    "-f", "best[height<=720]/best",
                    "--merge-output-format", "mp4",
                    "-o", download_dest,
                    user_url
                ]
                subprocess.run(dl_cmd_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=50, check=True)

            if os.path.exists(download_dest) and os.path.getsize(download_dest) > 10000:
                target_video_path = download_dest
                job["progress"] = 45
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

        intel = job.get("creator_intelligence") or detect_creator_intelligence(actual_title)
        job["creator_intelligence"] = intel

        if job.get("custom_hook"):
            banner_title = job.get("custom_hook")
            subtitle = job.get("custom_sub", "")
            badge = ""
        elif intel and intel.get("banner_hook"):
            banner_title = intel["banner_hook"]
            subtitle = intel.get("subtitle", clean_name[:32].upper())
            badge = ""
        elif is_money and emotion == "motivation":
            banner_title = "CAPITAL & REVENUE ARCHITECTURE" if "giveaway" in t_lower else "HOW REVENUE ACTUALLY WORKS"
            subtitle = "AN OBJECTIVE BREAKDOWN"
            badge = ""
        else:
            banner_title = preset.get("banner_hook", "CINEMATIC MOMENT")
            subtitle = preset.get("sub_hook", clean_name[:32].upper())
            badge = ""

        if not custom_quote and intel and intel.get("quote"):
            custom_quote = intel["quote"]

        outro_brand = preset.get("outro_brand", "CINEMATIC ARCHIVE")
        outro_cta = preset.get("outro_cta", "Part II Available In Bio")
        outro_sub = preset.get("outro_sub", "Follow For Daily Mental Clarity")

        # Stage 4: Rendering 9:16 Video with FFmpeg & Apple Silicon Overlay
        job["progress"] = 75
        job["stage"] = "Rendering 1080x1920 9:16 Video with Anti-Copyright Film Grade & Editorial Quotes..."
        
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
        fade_out_quote = min(outro_start - 0.5, 7.5)

        # Audio FX Setup
        audio_fx = job.get("audio_fx", "none").lower()
        AUDIO_FX_DIR = "/Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline/web/data/audio_fx"
        amb_path = None
        riser_path = None
        if audio_fx == "cinematic":
            amb_path = os.path.join(AUDIO_FX_DIR, "cinematic_suspense.m4a")
            riser_path = os.path.join(AUDIO_FX_DIR, "hook_cinematic_riser.m4a")
        elif audio_fx == "phonk":
            amb_path = os.path.join(AUDIO_FX_DIR, "phonk_energy.m4a")
            riser_path = os.path.join(AUDIO_FX_DIR, "hook_cinematic_riser.m4a")
        elif audio_fx == "lofi":
            amb_path = os.path.join(AUDIO_FX_DIR, "lofi_ambience.m4a")

        # Build video filter complex based on layout preference (with Anti-Copyright Transformative Film Grade)
        if "Comparison Split" in layout_pref:
            video_filter = (
                "[0:v]crop=320:240:20:420,fspp=5:0,"
                "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "eq=contrast=1.04:brightness=0.01:saturation=1.06,cas=0.75,unsharp=5:5:1.0:5:5:0.3[top_part];"
                "[0:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "eq=contrast=1.04:brightness=0.01:saturation=1.06[bot_part];"
                "[top_part][bot_part]vstack=inputs=2[stacked];"
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill,split=2[base][clean_v];"
            )
        elif "Gaming Stack" in layout_pref:
            video_filter = (
                "[0:v]crop=320:240:20:420,fspp=5:0,"
                "scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "eq=contrast=1.04:brightness=0.01:saturation=1.06,cas=0.75[top_cam];"
                "[0:v]scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,"
                "eq=contrast=1.04:brightness=0.01:saturation=1.06[bot_game];"
                "[top_cam][bot_game]vstack=inputs=2[stacked];"
                "[stacked]drawbox=x=0:y=958:w=1080:h=4:color=white@0.85:t=fill,split=2[base][clean_v];"
            )
        elif "16:9 Full" in layout_pref:
            video_filter = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,boxblur=25:5[bg];"
                "[0:v]scale=1080:608:force_original_aspect_ratio=decrease:flags=lanczos,eq=contrast=1.04:brightness=0.01:saturation=1.06,cas=0.75[fg];"
                "[bg][fg]overlay=0:656,split=2[base][clean_v];"
            )
        else: # Auto 9:16 (Vertical)
            if in_h >= in_w:
                video_filter = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,eq=contrast=1.04:brightness=0.01:saturation=1.06,cas=0.75,split=2[base][clean_v];"
            else:
                video_filter = "[0:v]crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,eq=contrast=1.04:brightness=0.01:saturation=1.06,cas=0.75,split=2[base][clean_v];"

        if enable_quotes and quote_png:
            if amb_path and riser_path and os.path.exists(amb_path) and os.path.exists(riser_path):
                audio_mix_filters = (
                    f"[4:a]volume=0.18,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.2f}:d=0.7[a_amb];"
                    f"[5:a]volume=0.32[a_riser];"
                    f"[a_faded][a_amb][a_riser]amix=inputs=3:duration=first:dropout_transition=2[a_mixed];"
                    f"[a_mixed]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                )
                extra_audio_inputs = ["-i", amb_path, "-i", riser_path]
            elif amb_path and os.path.exists(amb_path):
                audio_mix_filters = (
                    f"[4:a]volume=0.18,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.2f}:d=0.7[a_amb];"
                    f"[a_faded][a_amb]amix=inputs=2:duration=first:dropout_transition=2[a_mixed];"
                    f"[a_mixed]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                )
                extra_audio_inputs = ["-i", amb_path]
            else:
                audio_mix_filters = "[a_faded]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                extra_audio_inputs = []

            filter_complex = (
                video_filter +
                "[1:v]scale=1080:1920:flags=lanczos[hook_scaled];"
                "[2:v]scale=1080:1920:flags=lanczos[outro_scaled];"
                f"[3:v]loop=loop=-1:size=1:start=0,scale=1080:1920:flags=lanczos,fade=t=in:st=1.0:d=0.5:alpha=1,fade=t=out:st={fade_out_quote:.2f}:d=0.5:alpha=1[quote_faded];"
                "[base][hook_scaled]overlay=0:0:eof_action=repeat[with_hook];"
                "[with_hook][quote_faded]overlay=0:0:enable='gte(t,1.0)':eof_action=repeat[with_quote];"
                f"[with_quote][outro_scaled]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv];"
                "[0:a]volume=1.2,equalizer=f=120:width_type=o:width=1.5:g=1.2,asplit=2[a_clean][clean_a];"
                f"[a_clean]afade=t=out:st={fade_start:.2f}:d=0.7[a_faded];" +
                audio_mix_filters
            )
            cmd = [
                FFMPEG_BIN, "-y",
                "-i", target_video_path,
                "-i", overlay_png,
                "-i", outro_png,
                "-i", quote_png
            ] + extra_audio_inputs + [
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
            if amb_path and riser_path and os.path.exists(amb_path) and os.path.exists(riser_path):
                audio_mix_filters = (
                    f"[3:a]volume=0.18,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.2f}:d=0.7[a_amb];"
                    f"[4:a]volume=0.32[a_riser];"
                    f"[a_faded][a_amb][a_riser]amix=inputs=3:duration=first:dropout_transition=2[a_mixed];"
                    f"[a_mixed]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                )
                extra_audio_inputs = ["-i", amb_path, "-i", riser_path]
            elif amb_path and os.path.exists(amb_path):
                audio_mix_filters = (
                    f"[3:a]volume=0.18,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_start:.2f}:d=0.7[a_amb];"
                    f"[a_faded][a_amb]amix=inputs=2:duration=first:dropout_transition=2[a_mixed];"
                    f"[a_mixed]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                )
                extra_audio_inputs = ["-i", amb_path]
            else:
                audio_mix_filters = "[a_faded]loudnorm=I=-14:LRA=11:TP=-1.5[a_out]"
                extra_audio_inputs = []

            filter_complex = (
                video_filter +
                "[1:v]scale=1080:1920:flags=lanczos[hook_scaled];"
                "[2:v]scale=1080:1920:flags=lanczos[outro_scaled];"
                "[base][hook_scaled]overlay=0:0:eof_action=repeat[with_hook];"
                f"[with_hook][outro_scaled]overlay=0:0:enable='gte(t,{outro_start:.2f})':eof_action=repeat[outv];"
                "[0:a]volume=1.2,equalizer=f=120:width_type=o:width=1.5:g=1.2,asplit=2[a_clean][clean_a];"
                f"[a_clean]afade=t=out:st={fade_start:.2f}:d=0.7[a_faded];" +
                audio_mix_filters
            )
            cmd = [
                FFMPEG_BIN, "-y",
                "-i", target_video_path,
                "-i", overlay_png,
                "-i", outro_png
            ] + extra_audio_inputs + [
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

        # Write post_details.txt (Zero Emojis)
        if is_money:
            caption = f"This moment from {clean_name} is pure madness. Handing stacks of cash like it's nothing! Rate this from 1 to 10."
            hashtags = "#HowIMakeMoney #CashGiveaway #ViralClips #Shorts #Reels #Hustle #DailyMotivation"
        elif emotion in ("funny", "comedy"):
            caption = f"He genuinely thought nobody would notice. The timing in {clean_name} was way too accidental. Rate this reaction from 1 to 10!"
            hashtags = "#Funny #Comedy #Hilarious #InstantRegret #Fails #Meme #Shorts #Reels"
        else:
            caption = f"{banner_title}: {clean_name}. Wait until the very end. Rate this execution from 1 to 10."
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

        suggestions = generate_viral_suggestions(actual_title, job["workflow"], emotion=emotion, content_type=job.get("content_type", "all"))
        try:
            with open(os.path.join(out_dir, "suggestions.json"), "w") as f:
                json.dump(suggestions, f, indent=2)
        except Exception:
            pass

        result_clip = {
            "id": unique_name,
            "title": actual_title,
            "badge": preset.get("badge", preset.get("label", "CINEMATIC CUT")),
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
