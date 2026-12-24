"""Tes perbaikan: mapping parameter XML, sequence clip, upload opt-in."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cli.amr import parse_sequence
from render.engine import Renderer, RenderError
from render.preset_loader import get_preset

ROOT = Path(__file__).resolve().parent.parent


class TestFixes(unittest.TestCase):
    def test_xml_amount_mapped_to_canonical_param(self):
        p = get_preset("awakening")
        self.assertAlmostEqual(p.velocity, 1.30)
        self.assertAlmostEqual(p.shake, 0.30)
        self.assertAlmostEqual(p.rgb_shift, 0.08)
        self.assertNotIn("amount", p.params)

    def test_sequence_parser(self):
        self.assertEqual(parse_sequence("1,1,2,2"), [0, 0, 1, 1])
        self.assertIsNone(parse_sequence(None))
        with self.assertRaises(ValueError):
            parse_sequence("0,1")
        with self.assertRaises(ValueError):
            parse_sequence("1,x")

    def test_glow_keeps_setpts_speed(self):
        r = Renderer(width=540, height=960, fps=30)
        cmd = r._segment_cmd(
            ROOT / "assets/testcard.mp4", Path("/tmp/out.mp4"), 2.0,
            get_preset("glow"), None, 0,
        )
        fg = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("setpts=PTS/", fg)
        self.assertIn("split", fg)

    def test_dry_render_rejects_bad_sequence(self):
        r = Renderer(width=540, height=960, fps=30)
        with self.assertRaises(RenderError):
            r.render(
                clips=[ROOT / "assets/testcard.mp4"],
                audio=None,
                preset=get_preset("smooth"),
                output="/tmp/amr_bad_seq.mp4",
                dry=True,
                sequence=[5],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
