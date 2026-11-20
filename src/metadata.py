"""
Metadata Module: Generates viral Hinglish hooks, Instagram captions,
and targeted hashtags via Gemini API or OpenAI API.
"""

import os
import json
import re
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv()


class MetadataGenerator:
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get("llm", {})
        self.provider = os.getenv("LLM_PROVIDER", self.config.get("provider", "gemini")).lower()
        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.openai_key = os.getenv("OPENAI_API_KEY")

    def _generate_with_gemini(self, prompt: str) -> str:
        """Call Google Gemini API."""
        try:
            # Try new google-genai SDK first
            from google import genai
            client = genai.Client(api_key=self.gemini_key)
            model_name = self.config.get("gemini_model", "gemini-2.5-flash")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )
            return response.text
        except ImportError:
            # Fallback to google-generativeai legacy package
            import google.generativeai as legacy_genai
            legacy_genai.configure(api_key=self.gemini_key)
            model = legacy_genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            return response.text

    def _generate_with_openai(self, prompt: str) -> str:
        """Call OpenAI API."""
        from openai import OpenAI
        client = OpenAI(api_key=self.openai_key)
        model_name = self.config.get("openai_model", "gpt-4o-mini")
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a viral social media strategist specializing in Instagram Reels for gaming and reaction content."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7
        )
        return response.choices[0].message.content

    def _fallback_metadata(self, context_title: str) -> Dict[str, Any]:
        """Offline fallback metadata: Sarcastic, witty, universal English captions for global reach."""
        return {
            "hook_text": "Rockstar spent 12 years just on this detail... 💀",
            "captions": [
                "My current PC took one look at this footage and immediately requested early retirement. 💀 Still can't believe we got GTA 6 before flying cars. Will your setup survive this or is it time to sell a kidney? Drop your honest specs below. 👇🎮",
                "POV: You've been waiting since 2013 just to see NPCs look better than your real life friends. 😭 If this runs at 30 FPS on launch, I'm starting an angry support group. Who else is calling in sick for a whole month when this drops? 🚀🔥",
                "The fact that my PS5 is already sounding like a Boeing 747 just processing the trailer is deeply concerning. ✈️💀 Rate this visual leap from 1-10, and tag that friend whose PC will explode on the loading screen! 🎯👇"
            ],
            "hashtags": [
                "#GTA6", "#GTA6Trailer", "#GamingMemes", "#GamerRelatable", "#RockstarGames",
                "#GamingCommunity", "#GamerLife", "#PCGaming", "#PS5Gaming", "#NextGenGaming",
                "#UnhingedGamer", "#GamingReels", "#ViralGaming"
            ],
            "audio_vibe": "Moody Dark Phonk / Cyberpunk Synthwave / Fast Bass Drop"
        }

    def generate(self, video_title: str, transcript_snippet: str, is_split_screen: bool = True) -> Dict[str, Any]:
        """
        Generate Universal English sarcastic hooks, viral Instagram captions, and global hashtags.
        """
        prompt = f"""
You are the lead social media strategist for @unhingedgamer.co, an unhinged, sarcastic, high-retention global gaming meme and gameplay brand on Instagram.
Context:
- Video Title: "{video_title}"
- Audio/Transcript: "{transcript_snippet}"
- Format: {"Split-screen (Gameplay + Reaction)" if is_split_screen else "Single 9:16 fullscreen gameplay"}

Generate a strictly valid JSON response with keys:
1. "hook_text": Punchy, witty, sarcastic English hook banner (MAX 6-8 words, sarcastic gamer tone, 1-2 emojis).
2. "captions": Array of 3 distinct high-engagement sarcastic English captions:
   - Option 1: Relatable gamer pain / roasting specs & setups.
   - Option 2: Sarcastic hot-take driving heavy comment section debate.
   - Option 3: Punchy brain-rot / humorous roast tone matching @unhingedgamer.co.
3. "hashtags": Array of 12-15 universal global gaming hashtags (NO regional/local tags, strictly global English tags).
4. "audio_vibe": Recommended trending audio vibe.

Return ONLY raw JSON, without markdown code fences or conversational text.
"""
        raw_response = ""
        try:
            if self.provider == "gemini" and self.gemini_key:
                raw_response = self._generate_with_gemini(prompt)
            elif self.provider == "openai" and self.openai_key:
                raw_response = self._generate_with_openai(prompt)
            elif self.gemini_key:
                raw_response = self._generate_with_gemini(prompt)
            elif self.openai_key:
                raw_response = self._generate_with_openai(prompt)
            else:
                print("[Metadata] No API keys detected in .env. Using smart offline template.")
                return self._fallback_metadata(video_title)

            # Clean JSON if model returned markdown code block
            clean_json = raw_response.strip()
            clean_json = re.sub(r"^```(?:json)?", "", clean_json, flags=re.MULTILINE)
            clean_json = re.sub(r"```$", "", clean_json, flags=re.MULTILINE).strip()

            parsed = json.loads(clean_json)
            # Ensure keys exist
            if not parsed.get("hook_text"):
                parsed["hook_text"] = "Wait for his reaction at the end 🤯💀"
            return parsed

        except Exception as e:
            print(f"[Metadata] Warning: LLM generation error ({e}). Using robust fallback.")
            return self._fallback_metadata(video_title)
