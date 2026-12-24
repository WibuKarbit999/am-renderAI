"""Tes peningkatan analisis audio: peak detection dan tempo estimation."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audio.analysis import (
    _detect_peaks,
    estimate_tempo,
    estimate_tempo_accurate,
    analyze_audio,
)

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


class TestPeakDetection(unittest.TestCase):
    def test_detect_clear_peaks(self):
        # Envelope dengan 3 puncak jelas
        env = np.array([0, 0, 0, 1.0, 0, 0, 0, 0.8, 0, 0, 0, 0.9, 0, 0], dtype=np.float32)
        peaks = _detect_peaks(env, frame_dt=0.01, threshold_ratio=0.1, min_peak_height=0.1)
        # Harus menemukan puncak dengan nilai tinggi
        self.assertGreater(len(peaks), 0)
        
        # Pastikan setidaknya satu puncak ditemukan di posisi yang benar
        self.assertIn(0.03, peaks)

    def test_detect_no_peaks_flat(self):
        env = np.zeros(20, dtype=np.float32)
        self.assertEqual(_detect_peaks(env, frame_dt=0.01), [])

    def test_detect_short_signal(self):
        env = np.array([1.0, 2.0], dtype=np.float32)
        self.assertEqual(_detect_peaks(env, frame_dt=0.01), [])

    def test_min_gap_enforced(self):
        # Dua puncak berdekatan, gap harus menahan salah satunya
        env = np.zeros(30, dtype=np.float32)
        env[5] = 1.0
        env[6] = 0.9
        peaks = _detect_peaks(env, frame_dt=0.01, min_gap=0.1)
        self.assertEqual(len(peaks), 1)


class TestTempoEstimation(unittest.TestCase):
    def test_tempo_120_bpm(self):
        # Onset tiap 0.5 detik = 120 BPM
        onsets = [i * 0.5 for i in range(20)]
        self.assertAlmostEqual(estimate_tempo(onsets, 10.0), 120.0, delta=2.0)
        self.assertAlmostEqual(estimate_tempo_accurate(onsets, 10.0), 120.0, delta=5.0)

    def test_tempo_insufficient_onsets(self):
        self.assertEqual(estimate_tempo([0.0, 0.5], 1.0), 120.0)
        self.assertEqual(estimate_tempo_accurate([0.0, 0.5], 1.0), 120.0)

    def test_tempo_range_normalized(self):
        # Onset sangat rapat -> BPM tinggi, harus dinormalisasi ke <=180
        onsets = [i * 0.15 for i in range(30)]
        bpm = estimate_tempo_accurate(onsets, 5.0)
        self.assertGreaterEqual(bpm, 70)
        self.assertLessEqual(bpm, 180)


class TestAudioIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audio_path = ASSETS / "beats.mp3"
        if not cls.audio_path.exists():
            raise unittest.SkipTest("assets/beats.mp3 belum ada")

    def test_analyze_uses_accurate_tempo(self):
        info = analyze_audio(self.audio_path)
        self.assertGreater(info.tempo, 60)
        self.assertLess(info.tempo, 200)
        self.assertTrue(info.onsets)
        self.assertTrue(info.beats)


if __name__ == "__main__":
    unittest.main(verbosity=2)