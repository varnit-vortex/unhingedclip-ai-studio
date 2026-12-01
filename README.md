<div align="center">

# 🎬 UnhingedClip AI Studio
### **Drop in a long video. Get back captioned, ready-to-post 9:16 clips.**
*Self-Hosted AI Video Production Engine, Web Studio & CLI Pipeline — Built to Outperform Paid SaaS Clippers.*

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-EBU_R128_%26_CAS-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)](https://ffmpeg.org)
[![Faster-Whisper](https://img.shields.io/badge/Faster--Whisper-Word_Timestamps-FF6F00?style=for-the-badge)](https://github.com/SYSTRAN/faster-whisper)
[![Gemini](https://img.shields.io/badge/Gemini_2.5_Flash_%2B_GPT--4o-AI_Copywriter-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)

**One long video in. A week of shorts out. Zero recurring subscriptions. Zero watermarks.**

</div>

---

## 🎯 The Problem vs. UnhingedClip

Traditional online clipping SaaS tools lock 1080p exports behind monthly paywalls, slap watermarks over creator footage, crop out game HUDs/facecams with naive center-cropping, and stall when iterating captions.

**UnhingedClip** solves all four cleanly in a single self-hosted Python + FFmpeg + AI system:
1. **Smart Multi-Signal Highlight Detection:** Combines Audio RMS loudness spikes, YouTube *"Most Replayed"* heatmaps, and `faster-whisper` word-level keyword detection to slice **only the peak moments** without downloading 20 GB VODs.
2. **HUD & Facecam Preservation:** `GamingLayoutEngine` stacks `1080×960` top/bottom split tiers and enhances low-res corner facecams with `fspp` deblocking, Lanczos upscaling, and **AMD FidelityFX Contrast Adaptive Sharpening (`cas`)**.
3. **Instant 1-Second Hook Re-Burn:** Renders a clean mastered intermediate (`clean_base.mp4`) alongside `final_reel.mp4`, allowing creators to swap any of **15 AI-generated viral hooks & frosted quotes in ~1–2 seconds** via `-c:a copy` without re-downloading or re-encoding audio.
4. **Buttery HTML5 Video Scrubbing:** Custom multi-threaded **RFC-compliant HTTP `206 Partial Content`** byte-range streaming server (`ThreadingSimpleServer`) eliminates Safari/Chrome seeking freezes.

---

## 🏛️ End-to-End Architecture & Request Lifecycle

```mermaid
flowchart TD
    In([URL / 64KB Local Upload]) --> Clean[clean_youtube_url & Section Slicer]
    Clean --> Audio[FFmpeg 16kHz Mono WAV + YT Heatmap]
    Audio --> Brain{Highlight Engine}

    Brain -->|CLI Pipeline| Whisper[Faster-Whisper int8 + Multi-Signal Virality Score]
    Brain -->|Web Studio| Cascade[3-Tier Priority Cascade & 7-Archetype Creator Intel]

    Whisper --> Layout[GamingLayoutEngine: Split-Screen CAS / Ambient Blurred 9:16]
    Cascade --> Layout

    Layout --> CleanBase[(clean_base.mp4: Graded + -14 LUFS + Audio Ducking)]
    Layout --> AppKit[macOS AppKit JXA: 0.48 Alpha Frosted Quote & Banner PNGs]

    CleanBase --> Composite[FFmpeg Dual Composite + Word-Level .ASS Karaoke]
    AppKit --> Composite

    Composite --> Final([final_reel.mp4: 1080x1920 30fps H.264])
    Final --> Stream[HTTP 206 Range Streaming Studio Player]
    Stream -->|Click Any of 15 AI Hooks| Reburn[reburn_clip_hook in ~1-2s via -c:a copy]
    Reburn --> Stream
```

---

## ⚙️ Core Engineering Highlights

### 1. Zero-Stall HTTP `206 Partial Content` Streaming (`web/server.py`)
Standard `200 OK` responses stall single-threaded Python servers and break HTML5 `<video>` seeking in Chrome/Safari. `ThreadingSimpleServer` (`ThreadingMixIn`, `daemon_threads=True`) parses `Range: bytes=start-end` headers, seeks directly to `start`, streams in `64 KB` chunks with `Content-Range` / `Accept-Ranges: bytes`, handles `416` bounds safely, and catches `BrokenPipeError` cleanly during rapid timeline scrubbing.

### 2. Multi-Signal Virality Scorer (`src/clipper.py`)
Computes a normalized `0.0–1.0` RMS loudness curve (`1.0s` window, `0.5s` hop), emphasizing top 20% explosive vocal/reaction spikes over flat background audio:
- **With YouTube Heatmap:** `0.45 * audio_score + 0.35 * heatmap_score + 0.20 * keyword_score`
- **Local / Offline Files:** `0.70 * audio_score + 0.30 * keyword_score`
Enforces `>= 10s` non-overlapping separation across `top_k` viral segments.

### 3. Intelligent Layout & Facecam Recovery (`src/gaming_layout.py`)
- **Stacked Split-Screen (`1080×960` + `1080×960` + `4px` divider):** Restores small stream corner facecams (`320×240`) using `fspp=5:0` deblocking, Lanczos scaling (`flags=lanczos+accurate_rnd`), AMD FidelityFX (`cas=0.75`/`0.80`), and unsharp masking.
- **Ambient Full-Bleed Mode:** Wraps 16:9 gameplay over a `boxblur=25:5`/`30:5` background so minimaps and UI HUDs are never cropped out, with subtle transformative contrast (`1.04–1.05`) and saturation (`1.06–1.08`).

### 4. Word-Level Karaoke `.ASS` & `-14.0 LUFS` Mastering (`src/editor.py` & `web/clipper_worker.py`)
- Groups `faster-whisper` word timestamps into `4`-word phrases and emits per-word ASS override tags (`\c&H0000FFFF\fscx108\fscy108`) for crisp active yellow highlighting.
- Normalizes audio strictly to **EBU R128 `-14.0 LUFS` (`LRA=11`, `TP=-1.5 dBTP`)** while mixing 3 audio stems (`amix`: boosted speech + ducked background ambience at `0.18` + intro cinematic riser at `0.32`).

### 5. Non-Obstructive Frosted Overlays & Resilient AI Copywriter (`src/metadata.py`)
- Uses native macOS Apple AppKit (`osascript -l JavaScript`) to render anti-aliased `Georgia-Italic` translucent dark-glass (`0.48 alpha`) lower-third cards with zero emojis so faces stay unobstructed.
- Routes virality copywriting to **Google Gemini (`gemini-2.5-flash`)** or **OpenAI (`gpt-4o-mini`)** with markdown-fence stripping and seamless `_fallback_metadata()` offline templates so pipelines never crash without API keys.

---

## 🖥️ Web Studio Interface (`web/static/`)

- **Studio Dashboard (`index.html`):** Light/Dark theme switcher (`#0A0A0E` / `#FBFBFB`, Neon Cyan `#00F0FF`, Pink `#FF007F`, Purple `#7C3AED`), 5 Content Source filters, 7 Emotion cards, 4 Audio FX presets, and live 4-step pipeline progress tracking.
- **Interactive Player & Hook Re-Burn:** Toggleable YouTube Shorts vs. Instagram Reels safe-zone simulator, Creator Intelligence detection across 7 archetypes, and **15 categorized viral suggestions** (*Debates, Secrets, Memes, Loops*) with 1-click re-burning.
- **Direct Publishing Kit:** Generates `post_details.txt` + `suggestions.json` + thumbnail previews, plus a direct Reels publishing simulator modal.

---

## 📂 Repository Structure

```text
unhingedclip-ai-studio/
├── start_app.sh                 # One-click macOS ignition launcher (venv + FFmpeg check + port 8000)
├── main.py                      # CLI command center (--single, --split, --preview, --dry-run)
├── config.yaml                  # Tunable clip duration, LUFS, whisper size & ASS styling defaults
├── Dockerfile / docker-compose.yml
├── src/
│   ├── downloader.py            # yt-dlp time-section slicer, YouTube heatmap & 16kHz WAV extractor
│   ├── clipper.py               # RMS energy curve + faster-whisper + multi-signal virality scoring
│   ├── editor.py                # 9:16 renderer, .ass karaoke timing & -14 LUFS audio normalization
│   ├── gaming_layout.py         # Side-by-side comparison stacks, CAS facecam & ambient layouts
│   ├── metadata.py              # Gemini 2.5 Flash / GPT-4o-mini hook & hashtag engine + offline fallback
│   └── ffmpeg_utils.py          # Cross-path binary locator & libass/drawtext/cas filter verifier
├── web/
│   ├── server.py                # Threaded HTTP 206 range server, upload streaming & auth endpoints
│   ├── clipper_worker.py        # Background pipeline, Creator Intelligence, JXA overlays & 1s reburn
│   └── static/                  # Studio Dashboard (index.html) & Split-Screen Auth (login.html)
└── scripts/
    ├── download_ffmpeg_static.py
    ├── render_day1_ranking.py
    └── render_day2_ranking.py
```

---

## 🚀 Quickstart

### Option 1: Launch Web Studio (Recommended)
```bash
git clone https://github.com/varnit-vortex/unhingedclip-ai-studio.git
cd unhingedclip-ai-studio
./start_app.sh
```
Open **`http://localhost:8000`** in your browser.

### Option 2: CLI Production Mode
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Optional: add GEMINI_API_KEY or OPENAI_API_KEY

# Split-Screen (Gameplay + Reaction Cam)
python main.py --split "https://www.youtube.com/watch?v=VIDEO_A" "https://www.youtube.com/watch?v=VIDEO_B"

# Single Mode with 5s Quick Preview
python main.py --single "input_video.mp4" --preview
```

### Option 3: Docker
```bash
docker-compose up --build
```

---

## 👨‍💻 Author

**Varnit Bhardwaj**  
*Autonomous AI Systems & Media Pipeline Engineer*  
- Certified in **Agentic Systems & Design** — iHUB DivyaSampark, **IIT Roorkee** & Masai School *(9.4 / 10 Evaluation Excellence, 100% Attendance)*  
- GitHub: [@varnit-vortex](https://github.com/varnit-vortex) • Contra: [Varnit Bhardwaj](https://contra.com/varnit_bhardwaj_87yk7wt7/work)
