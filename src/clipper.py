"""
Clipper Module: Detects viral/high-energy moments using Audio RMS spikes,
YouTube heatmaps, and local speech excitement analysis.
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
    start_time: float
    end_time: float
    score: float
    reason: str
    transcript: str
    words: List[Dict[str, Any]]


class Clipper:
    def __init__(self, whisper_model_size: str = "base", compute_type: str = "int8"):
        self.whisper_model_size = whisper_model_size
        self.compute_type = compute_type
        self._whisper_model = None

    def _get_whisper_model(self):
        """Lazy load faster-whisper model."""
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
        Compute root-mean-square (RMS) loudness curve from 16kHz WAV file.
        Returns (timestamps, normalized_energy).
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

        # Normalize 0.0 - 1.0
        min_v = np.min(rms_arr)
        max_v = np.max(rms_arr)
        if max_v > min_v:
            norm_energy = (rms_arr - min_v) / (max_v - min_v)
        else:
            norm_energy = np.ones_like(rms_arr)

        return t_arr, norm_energy

    def transcribe_with_words(self, audio_path: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Transcribe audio and extract word-level timestamps.
        Passes normalized float32 numpy array to bypass PyAV decode bugs and boost speed.
        """
        model = self._get_whisper_model()

        # Load WAV directly into float32 numpy array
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
        """Heuristic score based on high-energy gaming & reaction keywords."""
        hype_keywords = [
            "omg", "oh my god", "no way", "what the", "bro", "bhai", "kya", "dekho",
            "crazy", "insane", "speed", "gta", "trailer", "look at", "what", "holy",
            "sh*t", "yooo", "wait", "dead", "screaming", "laugh", "impossible", "huge"
        ]
        text_lower = text.lower()
        count = sum(1 for kw in hype_keywords if kw in text_lower)
        # Scale between 0.0 and 1.0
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
        Score windows of `target_duration` seconds across the video and return top_k candidates.
        """
        print("[Clipper] Analyzing audio loudness and excitement peaks...")
        t_arr, energy_arr = self.compute_audio_energy(audio_wav)

        if total_duration is None:
            total_duration = float(t_arr[-1]) if len(t_arr) > 0 else target_duration

        print("[Clipper] Running Whisper for word-level transcription...")
        transcript_text, all_words = self.transcribe_with_words(audio_wav)

        # Sliding window step
        step_sec = 5.0
        candidates = []

        max_start = max(0.0, total_duration - target_duration)
        current_start = 0.0

        while current_start <= max_start:
            window_end = current_start + target_duration

            # 1. Audio Energy in this window (mean of top 20% loudest spikes)
            mask = (t_arr >= current_start) & (t_arr <= window_end)
            if np.any(mask):
                w_energy = energy_arr[mask]
                top_energy = np.sort(w_energy)[-int(max(1, len(w_energy) * 0.2)):]
                audio_score = float(np.mean(top_energy))
            else:
                audio_score = 0.5

            # 2. Heatmap Score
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

        # Sort by score descending
        candidates.sort(key=lambda x: x[0], reverse=True)

        # Pick top_k non-overlapping segments (at least 15s separation)
        selected_segments: List[ViralSegment] = []
        for cand in candidates:
            c_score, c_start, c_end, c_reason, c_text, c_words = cand
            # Check overlap with already selected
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

        # Fallback if no segments found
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
