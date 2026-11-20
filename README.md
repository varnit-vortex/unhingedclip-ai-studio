# GTA 6 & Gaming 9:16 Viral Reels Pipeline 🎬🔥

Automated, local content production pipeline in Python that transforms long-form gaming videos (GTA 6 gameplay/trailers, IShowSpeed reactions, Indian gamer clips) into viral-ready, transformative 9:16 Instagram Reels.

---

## ⚡ Features (Kamaal Ke Features)

1. **Split-Screen Mode (Transformative Layout):**
   - **Top 50%:** GTA 6 gameplay/trailer.
   - **Bottom 50%:** IShowSpeed or Indian gamer live reaction.
   - Divided with a clean separator, fully synchronized.
2. **Single Mode (Blurred 9:16 Crop):**
   - 16:9 gameplay automatically transformed into vertical 9:16 using a styled background blur and centered sharp gameplay.
3. **Automated Viral Moment Detection:**
   - Detects loud screams, hype moments, and excitement peaks using **Audio RMS Loudness spikes**.
   - Integrates **YouTube Heatmap data** ("Most Replayed" graph).
   - Fast local speech transcription with word-level timestamps via **`faster-whisper`**.
4. **Hinglish Hook Banner (First 3.5 Seconds):**
   - Bold, high-CTR Hinglish hook banner (e.g., *"Speed lost his mind over this GTA 6 detail 🤯"*).
5. **Karaoke-style Highlight Captions:**
   - Word-by-word active yellow highlight with black stroke burned directly into the lower third via `.ass` styling.
6. **Mastered Audio & Anti-Copyright Transformative Edits:**
   - Unified `1080x1920`, `30fps`, H.264 video.
   - Audio normalized to Instagram standard `-14 LUFS` via FFmpeg `loudnorm`.
   - Subtle dynamic zoom & color grading to create a unique transformative visual fingerprint.
7. **Publishing Kit (`post_details.txt`):**
   - 3 Hinglish caption options with emojis & CTAs.
   - 10–15 curated gaming & reaction hashtags.
   - Recommended trending audio vibe.

---

## 🛠️ Prerequisites & Installation

### 1. Install FFmpeg
Pipeline requires `ffmpeg` with `libass` support:
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt update && sudo apt install -y ffmpeg
```

### 2. Python Environment Setup
```bash
cd /Users/varnitsharma/.gemini/antigravity/scratch/gta_reels_pipeline

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. API Key Setup (Optional but Recommended)
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Open `.env` and add your **Google Gemini API Key** (free from [Google AI Studio](https://aistudio.google.com/)) or **OpenAI API Key**:
```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=AIzaSy...
```
*(Agar koi API key nahi doge, toh bhi pipeline smart offline Hinglish templates ke saath successfully chalegi!)*

---

## 🚀 How to Run (Kaise Run Karein)

### 1. Split-Screen Mode (Top GTA 6 Gameplay + Bottom Reaction)
```bash
python main.py --split "https://www.youtube.com/watch?v=QdBZY2fkU-0" "https://www.youtube.com/watch?v=example_reaction"
```
Or using local video files:
```bash
python main.py --split "gta6_clip.mp4" "speed_reaction.mp4"
```

### 2. Single Video Mode (9:16 Blurred Background Auto-Crop)
```bash
python main.py --single "https://www.youtube.com/watch?v=QdBZY2fkU-0"
```

### 3. Quick 5-Second Test Preview
Test the layout, captions, and hook banner in seconds without rendering the whole 30s:
```bash
python main.py --single "gta6_clip.mp4" --preview
```

### 4. Dry Run (Moment Detection & Metadata Only)
Find the top viral timestamps and generate Hinglish captions without running video encoding:
```bash
python main.py --single "gta6_clip.mp4" --dry-run
```

---

## 📂 Output Folder Structure

Har video process hone ke baad `output/YYYY-MM-DD/<clip_name>/` ke andar save hogi:
```text
output/2026-11-20/split_reel_1_Speed_Reacts/
├── final_reel.mp4       # 1080x1920 30fps H.264 Instagram Reel
├── subtitles.ass        # Word-level karaoke highlighted captions
└── post_details.txt     # 3 Hinglish Captions, 15 Hashtags, Audio vibe
```

---

## ⚙️ Configuration (`config.yaml`)
Aap `config.yaml` ke andar settings adjust kar sakte ho:
- `clip.min_duration` & `clip.max_duration` (Default: 25s - 40s)
- `video.target_lufs` (Default: -14.0 LUFS)
- `subtitles.highlight_color` (Default: Yellow `&H0000FFFF`)
- `hook_banner.duration_sec` (Default: 3.5s)
- `whisper.model_size` (Default: `base`, options: `tiny`, `base`, `small`)
