"""Tes interpolasi keyframe dengan kurva."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.keyframes import ease, interpolate, Keyframe


class TestKeyframes(unittest.TestCase):
    def test_ease_functions(self):
        # Linear should be identity
        self.assertEqual(ease("linear", 0.5), 0.5)
        self.assertEqual(ease("linear", 0.0), 0.0)
        self.assertEqual(ease("linear", 1.0), 1.0)
        
        # Ease in should make early values smaller
        self.assertLess(ease("easein", 0.5), 0.5)
        self.assertLess(ease("easein", 0.25), 0.25)
        
        # Ease out should make early values larger (fast start, slow end)
        self.assertGreater(ease("easeout", 0.5), 0.5)
        self.assertGreater(ease("easeout", 0.25), 0.25)
        
        # EaseInOut should be symmetric: f(0.5)=0.5, slow near edges
        self.assertAlmostEqual(ease("easeinout", 0.5), 0.5)
        self.assertLess(ease("easeinout", 0.25), 0.25)
        self.assertGreater(ease("easeinout", 0.75), 0.75)
        
        # Test unknown curve defaults to linear
        self.assertEqual(ease("unknown", 0.5), 0.5)
        
    def test_interpolate_basic(self):
        # Linear interpolation between two points
        kfs = [Keyframe(0.0, 10.0), Keyframe(1.0, 20.0)]
        self.assertEqual(interpolate(kfs, 0.0, 0.0), 10.0)
        self.assertEqual(interpolate(kfs, 1.0, 0.0), 20.0)
        self.assertEqual(interpolate(kfs, 0.5, 0.0), 15.0)  # Halfway
        
    def test_interpolate_with_curve(self):
        # Test curve interpolation changes the result from linear
        kfs = [Keyframe(0.0, 10.0, "easein"), Keyframe(1.0, 20.0, "easeout")]
        result = interpolate(kfs, 0.5, 0.0)
        # Segmen memakai kurva keyframe tujuan (b.curve = easeout),
        # jadi di t=0.5 hasilnya lebih besar dari linear 15.0
        self.assertGreater(result, 15.0)
        
        # Verify linear still works when no curves
        kfs_linear = [Keyframe(0.0, 10.0, "linear"), Keyframe(1.0, 20.0, "linear")]
        self.assertEqual(interpolate(kfs_linear, 0.5, 0.0), 15.0)
        
    def test_interpolate_edge_cases(self):
        # Empty keyframes
        self.assertEqual(interpolate([], 0.5, 10.0), 10.0)
        
        # Single keyframe
        kfs = [Keyframe(0.5, 15.0)]
        self.assertEqual(interpolate(kfs, 0.0, 0.0), 15.0)
        self.assertEqual(interpolate(kfs, 1.0, 0.0), 15.0)
        
        # Outside bounds
        kfs = [Keyframe(0.0, 10.0), Keyframe(1.0, 20.0)]
        self.assertEqual(interpolate(kfs, -1.0, 0.0), 10.0)  # Below minimum
        self.assertEqual(interpolate(kfs, 2.0, 0.0), 20.0)  # Above maximum


if __name__ == "__main__":
    unittest.main(verbosity=2)