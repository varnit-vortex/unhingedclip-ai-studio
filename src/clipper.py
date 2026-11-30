"""
=============================================================================
FILE: src/clipper.py
WHAT THIS FILE DOES:
    This is the "Brain" of our automated video clipping engine!
    
    Imagine having an assistant watch a 2-hour video with you and tap you on the
    shoulder saying: "Hey, right here at 14:32 is where Speed started screaming
    and the chat went crazy!" That is exactly what this file does automatically:
    
    1. Audio Energy (RMS): It listens to the sound waveform. When people laugh,
       yell, scream, or crash their car, the volume spikes upwards.
    2. YouTube Heatmap: It looks at YouTube's replay graph to see where real
       viewers repeatedly watched moments.
    3. AI Speech Transcription (Whisper): It listens to every word and checks
       for excitement keywords ("OMG", "No way", "Bro", "Bhai", "Look at this").
       
    By combining these signals into a Virality Score, it pinpoints the absolute
    best 30-to-60-second clips ready for TikTok, Instagram Reels, and YouTube Shorts.
=============================================================================
"""

import os
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from scipy.io import wavfile

# Compatibility patch for PyAV >= 14 with faster-whisper
try:
    import av
    _orig_av_open = av.open
    def _safe_av_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return _orig_av_open(*args, **kwargs)
    av.open = _safe_av_open
except Exception:
    pass

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None


@dataclass
class ViralSegment:
    """
    Represents a single high-potential viral video clip found by our Clipper.
    
    Attributes:
        start_time: Timestamp in seconds where the clip starts (e.g. 45.2).
        end_time: Timestamp in seconds where the clip ends (e.g. 75.2).
        score: A number between 0.0 and 1.0 indicating virality (higher is better!).
        reason: Plain-text explanation of why this was chosen (e.g. "LoudnessSpike=0.92").
        transcript: Full text spoken by people during this clip window.
        words: Exact word-by-word timestamps used later for animated karaoke subtitles.
    """
    start_time: float
    end_time: float
    score: float
    reason: str
    transcript: str
    words: List[Dict[str, Any]]


class Clipper:
    """
    The Clipper class handles audio analysis, speech recognition, and intelligent
    window scoring to locate the most viral moments in any video.
    """

    def __init__(self, whisper_model_size: str = "base", compute_type: str = "int8"):
        """
        Initializes the Clipper settings.
        
        Why 'base' and 'int8'?
            - 'base' is an optimal Whisper model size: fast, lightweight, and very accurate.
            - 'int8' quantizes numbers into 8-bit integers, making AI inference 3x faster
              and using 70% less computer memory!
              
        Arguments:
            whisper_model_size: Size of Whisper AI model ("tiny", "base", "small", "medium").
            compute_type: Computation precision ("int8", "float16", or "float32").
        """
        self.whisper_model_size = whisper_model_size
        self.compute_type = compute_type
        self._whisper_model = None

    def _get_whisper_model(self):
        """
        Loads the faster-whisper AI model into memory only when we actually need it (Lazy Loading).
        
        Why lazy load?
            Loading AI models takes a few seconds and consumes RAM. If you're just doing
            a quick task that doesn't need speech transcription, we don't waste your computer's RAM!
        """
        if self._whisper_model is None:
            if WhisperModel is None:
                raise ImportError("faster-whisper is not installed. Run: pip install -r requirements.txt")
            print(f"[Whisper] Loading local '{self.whisper_model_size}' model ({self.compute_type})...")
            self._whisper_model = WhisperModel(
                self.whisper_model_size,
                device="auto",
                compute_type=self.compute_type
            )
        return self._whisper_model

    def compute_audio_energy(self, wav_path: str, window_sec: float = 1.0, hop_sec: float = 0.5) -> Tuple[np.ndarray, np.ndarray]:
        """
        Computes the volume/energy curve (Root Mean Square) over time from a WAV audio file.
        
        How it works:
            1. We read the raw audio samples into numbers.
            2. We slide a 1-second window along the audio, taking measurements every 0.5 seconds.
            3. We square the sound wave numbers and take the square root (RMS).
            4. We normalize the result between 0.0 (silent) and 1.0 (loudest scream/explosion).
            
        Arguments:
            wav_path: File path to the 16kHz mono WAV audio file.
            window_sec: Measurement window duration in seconds (default: 1.0s).
            hop_sec: Step size between window measurements (default: 0.5s).
            
        Returns:
            A tuple `(timestamps, normalized_energy)` where both are numpy arrays.
        """
        sr, data = wavfile.read(wav_path)
        if data.dtype == np.int16:
            data = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            data = data.astype(np.float32) / 2147483648.0

        if len(data.shape) > 1:
            data = np.mean(data, axis=1)

        window_samples = int(window_sec * sr)
        hop_samples = int(hop_sec * sr)

        if len(data) < window_samples:
            return np.array([0.0]), np.array([1.0])

        rms_values = []
        timestamps = []

        for i in range(0, len(data) - window_samples, hop_samples):
            chunk = data[i : i + window_samples]
            rms = np.sqrt(np.mean(chunk**2) + 1e-9)
            rms_values.append(rms)
            timestamps.append(i / float(sr))

        rms_arr = np.array(rms_values)
        t_arr = np.array(timestamps)

        # Normalize between 0.0 and 1.0
        min_v = np.min(rms_arr)
        max_v = np.max(rms_arr)
        if max_v > min_v:
            norm_energy = (rms_arr - min_v) / (max_v - min_v)
        else:
            norm_energy = np.ones_like(rms_arr)

        return t_arr, norm_energy

    def transcribe_with_words(self, audio_path: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Transcribes speech into text and extracts exact millisecond timestamps for each word.
        
        Why word-level timestamps matter:
            To create those popular MrBeast/TikTok-style karaoke captions where words
            light up in bright yellow as they are spoken, we need to know exactly when
            each word starts and ends!
            
        Arguments:
            audio_path: File path to the WAV audio file.
            
        Returns:
            A tuple `(full_transcript_text, all_words_list)` where `all_words_list` contains:
            [{'word': 'BRO', 'start': 1.25, 'end': 1.60, 'probability': 0.99}, ...]
        """
        model = self._get_whisper_model()

        # Load WAV directly into float32 numpy array to bypass PyAV decoder issues
        sr, data = wavfile.read(audio_path)
        if data.dtype == np.int16:
            audio_np = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            audio_np = data.astype(np.float32) / 2147483648.0
        elif data.dtype == np.uint8:
            audio_np = (data.astype(np.float32) - 128.0) / 128.0
        else:
            audio_np = data.astype(np.float32)

        if len(audio_np.shape) > 1:
            audio_np = np.mean(audio_np, axis=1)

        segments, info = model.transcribe(
            audio_np,
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )

        full_transcript = []
        all_words = []

        for seg in segments:
            full_transcript.append(seg.text)
            if seg.words:
                for w in seg.words:
                    all_words.append({
                        "word": w.word.strip(),
                        "start": round(w.start, 2),
                        "end": round(w.end, 2),
                        "probability": round(w.probability, 2)
                    })

        return " ".join(full_transcript), all_words

    def _get_excitement_keyword_score(self, text: str) -> float:
        """
        Scores spoken text based on high-energy buzzwords and conversational hype triggers.
        
        Examples:
            "OMG look at that bro!" -> high score!
            "Okay so in step 4 we open the file..." -> low excitement score.
            
        Arguments:
            text: A snippet of transcribed text from the video.
            
        Returns:
            A float score between 0.0 and 1.0.
        """
        hype_keywords = [
            "omg", "oh my god", "no way", "what the", "bro", "bhai", "kya", "dekho",
            "crazy", "insane", "speed", "gta", "trailer", "look at", "what", "holy",
            "sh*t", "yooo", "wait", "dead", "screaming", "laugh", "impossible", "huge"
        ]
        text_lower = text.lower()
        count = sum(1 for kw in hype_keywords if kw in text_lower)
        # Scale smoothly between 0.0 and 1.0
        return min(count / 4.0, 1.0)

    def find_viral_segments(
        self,
        audio_wav: str,
        heatmap_data: List[Dict[str, float]],
        target_duration: float = 30.0,
        top_k: int = 3,
        total_duration: Optional[float] = None
    ) -> List[ViralSegment]:
        """
        Finds the top `top_k` viral segments in a video by sliding a target duration window
        across the entire timeline and evaluating a combined virality formula.
        
        The Virality Scoring Formula:
            When YouTube heatmap data is available:
                Score = (45% Loudness Energy) + (35% Heatmap Replay) + (20% Spoken Hype Words)
            When processing offline or without heatmap:
                Score = (70% Loudness Energy) + (30% Spoken Hype Words)
                
        Non-Overlapping Logic:
            To ensure variety, we make sure the chosen clips don't overlap each other
            (at least 10–15 seconds separation between clips).
            
        Arguments:
            audio_wav: Path to the 16kHz WAV audio file.
            heatmap_data: Replay heatmap data extracted from YouTube.
            target_duration: Desired length of each reel in seconds (e.g. 30.0s).
            top_k: Number of best clips to return (default: 3).
            total_duration: Optional total video length in seconds.
            
        Returns:
            A list of `ViralSegment` objects sorted by virality score descending.
        """
        print("[Clipper] Analyzing audio loudness and excitement peaks...")
        t_arr, energy_arr = self.compute_audio_energy(audio_wav)

        if total_duration is None:
            total_duration = float(t_arr[-1]) if len(t_arr) > 0 else target_duration

        print("[Clipper] Running Whisper for word-level transcription...")
        transcript_text, all_words = self.transcribe_with_words(audio_wav)

        # Sliding window step: check a new window every 5 seconds
        step_sec = 5.0
        candidates = []

        max_start = max(0.0, total_duration - target_duration)
        current_start = 0.0

        while current_start <= max_start:
            window_end = current_start + target_duration

            # 1. Audio Energy in this window (average of the top 20% loudest moments)
            mask = (t_arr >= current_start) & (t_arr <= window_end)
            if np.any(mask):
                w_energy = energy_arr[mask]
                top_energy = np.sort(w_energy)[-int(max(1, len(w_energy) * 0.2)):]
                audio_score = float(np.mean(top_energy))
            else:
                audio_score = 0.5

            # 2. Heatmap Score: how much people replayed this section
            heatmap_score = 0.0
            if heatmap_data:
                matching_points = [
                    p["value"] for p in heatmap_data
                    if (p["start_time"] <= window_end and p["end_time"] >= current_start)
                ]
                if matching_points:
                    heatmap_score = float(np.mean(matching_points))

            # 3. Transcript & Keyword excitement in this window
            window_words = [
                w for w in all_words
                if w["start"] >= current_start and w["end"] <= window_end
            ]
            window_text = " ".join(w["word"] for w in window_words)
            keyword_score = self._get_excitement_keyword_score(window_text)

            # Combined Score Formula
            if heatmap_data:
                combined_score = (0.45 * audio_score) + (0.35 * heatmap_score) + (0.20 * keyword_score)
                reason = f"Loudness={audio_score:.2f}, Heatmap={heatmap_score:.2f}, KeywordScore={keyword_score:.2f}"
            else:
                combined_score = (0.70 * audio_score) + (0.30 * keyword_score)
                reason = f"LoudnessSpike={audio_score:.2f}, KeywordExcitement={keyword_score:.2f}"

            candidates.append((
                combined_score,
                current_start,
                window_end,
                reason,
                window_text,
                window_words
            ))

            current_start += step_sec

        # Sort by virality score descending (highest score first)
        candidates.sort(key=lambda x: x[0], reverse=True)

        # Pick top_k non-overlapping segments (at least 10s separation)
        selected_segments: List[ViralSegment] = []
        for cand in candidates:
            c_score, c_start, c_end, c_reason, c_text, c_words = cand
            # Check overlap with already selected segments
            overlap = False
            for s in selected_segments:
                if not (c_end <= s.start_time + 10.0 or c_start >= s.end_time - 10.0):
                    overlap = True
                    break
            if not overlap:
                selected_segments.append(ViralSegment(
                    start_time=round(c_start, 2),
                    end_time=round(c_end, 2),
                    score=round(c_score, 3),
                    reason=c_reason,
                    transcript=c_text,
                    words=c_words
                ))
            if len(selected_segments) >= top_k:
                break

        # Fallback if no candidate was found (e.g. video was too short)
        if not selected_segments:
            selected_segments.append(ViralSegment(
                start_time=0.0,
                end_time=min(target_duration, total_duration),
                score=1.0,
                reason="Default initial window",
                transcript=transcript_text[:200],
                words=all_words[:50]
            ))

        return selected_segments
