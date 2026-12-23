"""Tes parser XML, analisis audio, dan render engine."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.xml_parser import parse_xml, load_presets
from audio.analysis import analyze_audio, grid_cuts
from render.presets import PRESETS
from render.preset_loader import all_presets
from render.engine import Renderer, probe_duration

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


class TestXMLParser(unittest.TestCase):
    def test_load_all_presets(self):
        presets = load_presets(ROOT / "presets")
        self.assertTrue(len(presets) >= 5, f"preset cuma {list(presets)}")
        self.assertIn("velocity", presets)

    def test_velocity_params(self):
        proj = parse_xml(ROOT / "presets/velocity.xml")
        self.assertEqual(proj.width, 1080)
        self.assertEqual(proj.height, 1920)
        self.assertTrue(proj.effects)
        self.assertTrue(proj.beat_sync)

    def test_keyframes(self):
        proj = parse_xml(ROOT / "presets/shake.xml")
        zoom = next(e for e in proj.effects if e.type == "zoom")
        self.assertTrue(zoom.keyframes)
        self.assertEqual(zoom.keyframes[0].t, 0.0)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            parse_xml(ROOT / "presets/tidak_ada.xml")


class TestAudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audio_path = ASSETS / "beats.mp3"
        if not cls.audio_path.exists():
            raise unittest.SkipTest("assets/beats.mp3 belum ada")

    def test_analyze(self):
        info = analyze_audio(self.audio_path)
        self.assertAlmostEqual(info.duration, 8.0, delta=0.2)
        self.assertTrue(info.onsets, "onset kosong")
        self.assertGreater(info.tempo, 60)

    def test_grid_cuts(self):
        info = analyze_audio(self.audio_path)
        cuts = grid_cuts(info.duration, 2, info.beats)
        self.assertEqual(cuts[0], 0.0)
        self.assertGreater(len(cuts), 2)


class TestPresets(unittest.TestCase):
    def test_builtin_and_xml(self):
        presets = all_presets()
        for name in ("smooth", "velocity", "twixtor", "shake", "glow", "glitch"):
            self.assertIn(name, presets)
        self.assertTrue(all(p.params for p in presets.values()))


class TestRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip = ASSETS / "testcard.mp4"
        if not cls.clip.exists():
            raise unittest.SkipTest("assets/testcard.mp4 belum ada")

    def test_probe(self):
        self.assertGreater(probe_duration(self.clip), 1.0)

    def test_render_dry(self):
        r = Renderer(width=540, height=960, fps=30)
        out = r.render(clips=[self.clip], audio=ASSETS / "beats.mp3",
                       preset=PRESETS["velocity"], output="/tmp/amr_dry.mp4", dry=True)
        self.assertEqual(Path(out).name, "amr_dry.mp4")

    def test_render_real(self):
        r = Renderer(width=540, height=960, fps=30)
        out = Path("/tmp/amr_test.mp4")
        r.render(clips=[self.clip], audio=ASSETS / "beats.mp3",
                 preset=PRESETS["smooth"], output=out)
        self.assertTrue(out.exists() and out.stat().st_size > 10_000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
