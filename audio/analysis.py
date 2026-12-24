"""Analisis audio: beat, onset, tempo, energi. Pakai numpy + ffmpeg (tanpa librosa)."""
from __future__ import annotations

import subprocess
import tempfile
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SR = 22050


@dataclass
class AudioInfo:
    duration: float
    sr: int = SR
    tempo: float = 120.0
    beats: list[float] = field(default_factory=list)
    onsets: list[float] = field(default_factory=list)
    rms: np.ndarray | None = None
    fps: int = 30

    def beat_at(self, t: float) -> float:
        """Jarak ke onset terdekat (detik)."""
        if not self.onsets:
            return 999.0
        idx = int(np.searchsorted(self.onsets, t))
        cand = []
        if idx > 0:
            cand.append(t - self.onsets[idx - 1])
        if idx < len(self.onsets):
            cand.append(self.onsets[idx] - t)
        return abs(min(cand)) if cand else 999.0

    def energy_at(self, t: float) -> float:
        """RMS ternormalisasi 0..1 di sekitar waktu t."""
        if self.rms is None or self.rms.size == 0:
            return 0.5
        idx = min(int(t * SR), self.rms.size - 1)
        i0 = max(0, idx - SR // 20)
        i1 = min(self.rms.size, idx + SR // 20)
        seg = self.rms[i0:i1]
        if seg.size == 0:
            return 0.5
        peak = float(np.max(self.rms)) or 1.0
        return float(np.mean(seg) / peak)


def _decode(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-i", str(path),
            "-ac", "1", "-ar", str(sr), "-f", "wav", wav_path,
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        with wave.open(wav_path, "rb") as w:
            data = w.readframes(w.getnframes())
        return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
    finally:
        Path(wav_path).unlink(missing_ok=True)


def _rms_envelope(x: np.ndarray, hop: int = 512) -> np.ndarray:
    if x.size < hop:
        return np.array([float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0], dtype=np.float32)
    n = x.size // hop
    x = x[: n * hop].reshape(n, hop)
    return np.sqrt(np.mean(x ** 2, axis=1)).astype(np.float32)


def _onset_envelope(x: np.ndarray, hop: int = 512) -> tuple[np.ndarray, float]:
    """Energy flux sederhana: turunan positif energi frame."""
    n = x.size // hop
    if n < 2:
        return np.zeros(1), hop / SR
    frames = x[: n * hop].reshape(n, hop)
    env = np.sqrt(np.mean(frames ** 2, axis=1))
    # low-pass halus
    kernel = np.array([0.25, 0.5, 0.25])
    env = np.convolve(env, kernel, mode="same")
    flux = np.maximum(0.0, np.diff(env, prepend=env[0]))
    return flux.astype(np.float32), hop / SR


def _detect_peaks(env: np.ndarray, frame_dt: float, threshold_ratio: float = 0.25,
                  min_gap: float = 0.18, min_peak_height: float = 0.0) -> list[float]:
    if env.size < 3:
        return []
    
    # Improved threshold calculation
    median_env = np.median(env)
    std_env = np.std(env)
    if std_env == 0:
        std_env = 1.0
    
    # Adaptive threshold: combine percentile with dynamic threshold based on signal statistics
    adaptive_threshold = max(min_peak_height, 
                            median_env + std_env * 0.5,  # Mean + 0.5 * std
                            np.percentile(env, 75) * threshold_ratio + 
                            np.max(env) * 0.35)  # Original formula as fallback
    
    if adaptive_threshold <= 0:
        return []
        
    gap = max(1, int(min_gap / frame_dt))
    peaks: list[int] = []
    
    # Enhanced peak detection with multiple criteria
    for i in range(1, env.size - 1):
        # Peak conditions: local maximum with sufficient height
        is_peak = (env[i] > env[i - 1] and 
                  env[i] > env[i + 1] and 
                  env[i] > adaptive_threshold)
        
        if is_peak:
            # Check if peak is sufficiently distinct from neighbors
            neighbor_avg = (env[i-1] + env[i+1]) / 2
            if env[i] > neighbor_avg * 1.2:  # Peak should be 20% higher than neighbors
                if peaks and i - peaks[-1] < gap:
                    # Replace closer peak if this one is stronger
                    if env[i] > env[peaks[-1]]:
                        peaks[-1] = i
                else:
                    peaks.append(i)
    
    return [round(p * frame_dt, 4) for p in peaks]


def estimate_tempo(onsets: list[float], duration: float) -> float:
    if len(onsets) < 4 or duration <= 0:
        return 120.0
    arr = np.array(onsets, dtype=np.float64)
    diffs = np.diff(arr)
    diffs = diffs[diffs > 0.2]
    if diffs.size == 0:
        return 120.0
    med = float(np.median(diffs))
    if med <= 0:
        return 120.0
    bpm = 60.0 / med
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return round(bpm, 1)


def estimate_tempo_accurate(onsets: list[float], duration: float) -> float:
    """Tempo estimation yang lebih akurat menggunakan autocorrelation."""
    if len(onsets) < 4 or duration <= 0:
        return 120.0
    
    # Convert onsets to time differences
    diffs = np.diff(np.array(onsets))
    diffs = diffs[diffs > 0.2]  # Filter out very short intervals
    
    if diffs.size == 0:
        return 120.0
    
    # Use autocorrelation for better tempo estimation
    # Calculate autocorrelation of intervals
    corr = np.correlate(diffs, diffs, mode='full')
    corr = corr[len(corr)//2:]  # Take positive lags
    
    # Find peaks in correlation
    peak_indices = []
    for i in range(1, len(corr)-1):
        if corr[i] > corr[i-1] and corr[i] > corr[i+1] and corr[i] > np.mean(corr) * 0.3:
            peak_indices.append(i)
    
    # Select the most prominent peak (usually the first significant one)
    if peak_indices:
        # Look for peaks that correspond to reasonable BPM ranges (60-200 BPM)
        candidate_periods = [corr[i] for i in peak_indices if 0.3 <= 60.0 / diffs[0] / (i + 1) <= 3.0]
        if candidate_periods:
            best_peak_idx = peak_indices[np.argmax(candidate_periods)]
            # Estimate period from lag
            estimated_period = best_peak_idx / len(diffs)
            if estimated_period > 0:
                bpm = 60.0 / estimated_period
                # Normalize to standard BPM range  
                while bpm < 70:
                    bpm *= 2
                while bpm > 180:
                    bpm /= 2
                return round(bpm, 1)
    
    # Fallback to median-based estimation
    med = float(np.median(diffs))
    if med <= 0:
        return 120.0
    bpm = 60.0 / med
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return round(bpm, 1)


def snap_to_beats(times: list[float], beats: list[float], max_dist: float = 0.35) -> list[float]:
    out = []
    for t in times:
        if not beats:
            out.append(t)
            continue
        nearest = min(beats, key=lambda b: abs(b - t))
        out.append(nearest if abs(nearest - t) <= max_dist else t)
    return out


def grid_cuts(duration: float, beat_every: int, beats: list[float],
              fallback_bpm: float = 120.0) -> list[float]:
    """Titik potong berdasarkan tiap N beat; fallback grid konstan bila beat tak ada."""
    if beats:
        step = max(1, int(beat_every))
        cuts = [0.0] + [b for i, b in enumerate(beats) if (i + 1) % step == 0]
    else:
        step = 60.0 / max(fallback_bpm, 1.0) * max(1, int(beat_every))
        cuts = list(np.arange(0.0, duration + 1e-6, step))
    cuts = sorted({round(c, 4) for c in cuts if 0 <= c < duration})
    if not cuts or cuts[0] != 0.0:
        cuts.insert(0, 0.0)
    if cuts[-1] < duration:
        cuts.append(round(duration, 4))
    return cuts


def analyze_audio(path: str | Path, fallback_bpm: float = 120.0) -> AudioInfo:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Audio tidak ditemukan: {path}")
    x = _decode(path)
    duration = round(x.size / SR, 4)
    rms = _rms_envelope(x)
    flux, frame_dt = _onset_envelope(x)
    onsets = _detect_peaks(flux, frame_dt)
    tempo = estimate_tempo_accurate(onsets, duration) or fallback_bpm
    # beats = onset yang selaras grid tempo
    beat_period = 60.0 / tempo
    beats: list[float] = []
    if onsets:
        t = onsets[0]
        while t < duration:
            beats.append(round(t, 4))
            t += beat_period
    return AudioInfo(duration=duration, tempo=tempo, beats=beats, onsets=onsets, rms=rms)
