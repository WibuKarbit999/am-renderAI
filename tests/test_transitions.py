"""Tes transisi custom."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from render.engine import Renderer
from render.presets import PRESETS

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


class TestTransitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip = ASSETS / "testcard.mp4"
        cls.audio = ASSETS / "beats.mp3"
        if not cls.clip.exists() or not cls.audio.exists():
            raise unittest.SkipTest("assets tidak lengkap")

    def test_custom_transitions(self):
        r = Renderer(width=540, height=960, fps=30)
        
        # Uji semua jenis transisi
        for trans in ['dissolve', 'whip', 'spin', 'zoom', 'cut']:
            with self.subTest(transition=trans):
                out = f"/tmp/amr_test_{trans}.mp4"
                # Dry run untuk memastikan tidak error
                result = r.render(
                    clips=[self.clip], 
                    audio=self.audio,
                    preset=PRESETS['smooth'], 
                    output=out, 
                    transition=trans,
                    dry=True
                )
                self.assertEqual(Path(result).name, f"amr_test_{trans}.mp4")


if __name__ == "__main__":
    unittest.main(verbosity=2)