"""Tes auto preset: analisis audio -> rekomendasi gambar -> XML preset."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audio.analysis import analyze_audio
from render.auto_preset import (
    build_preset_xml,
    build_sequence,
    preset_params,
    recommended_images,
)

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "assets/beats.mp3"


class TestAutoPreset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not AUDIO.exists():
            raise unittest.SkipTest("assets/beats.mp3 belum ada")
        cls.info = analyze_audio(AUDIO)

    def test_recommendation_consistent(self):
        plan = recommended_images(self.info)
        self.assertGreaterEqual(plan["segments"], 1)
        self.assertGreaterEqual(plan["ideal_images"], 1)
        self.assertLessEqual(plan["ideal_images"], plan["segments"])
        self.assertEqual(len(plan["image_range"]), 2)

    def test_preset_params_ranges(self):
        params = preset_params(self.info)
        self.assertGreaterEqual(params["velocity"], 1.0)
        self.assertLessEqual(params["velocity"], 1.6)
        self.assertGreaterEqual(params["zoom"], 1.0)
        self.assertLessEqual(params["shake"], 1.0)
        self.assertGreaterEqual(params["rgb_shift"], 0.0)

    def test_build_preset_xml(self):
        xml, meta = build_preset_xml("test_auto", self.info)
        self.assertIn('<am-preset name="test_auto"', xml)
        self.assertIn("<beat every=", xml)
        self.assertIn("transition=", xml)
        self.assertIn(meta["transition"], ("dissolve", "whip", "cut"))

    def test_build_sequence_distributes(self):
        self.assertEqual(build_sequence(1, 5), [0, 0, 0, 0, 0])
        seq = build_sequence(3, 7)
        self.assertEqual(len(seq), 7)
        self.assertEqual(set(seq), {0, 1, 2})
        self.assertEqual(seq, sorted(seq))


if __name__ == "__main__":
    unittest.main(verbosity=2)
