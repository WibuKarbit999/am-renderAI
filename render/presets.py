"""Preset bawaan (built-in) am-renderAI.

Struktur sama dengan XML preset: dict params + keyframes, supaya hasil parse
XML user dan preset internal bisa dipakai renderer yang sama.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Preset:
    name: str
    description: str = ""
    width: int = 1080
    height: int = 1920
    fps: int = 30
    params: dict[str, Any] = field(default_factory=dict)
    beat_every: int = 4
    transition: str = "dissolve"

    @property
    def velocity(self) -> float:
        return float(self.params.get("velocity", 1.0))

    @property
    def smooth(self) -> float:
        return float(self.params.get("smooth", 0.0))

    @property
    def shake(self) -> float:
        return float(self.params.get("shake", 0.0))

    @property
    def zoom(self) -> float:
        return float(self.params.get("zoom", 1.0))

    @property
    def blur(self) -> float:
        return float(self.params.get("blur", 0.0))

    @property
    def glow(self) -> float:
        return float(self.params.get("glow", 0.0))

    @property
    def rgb_shift(self) -> float:
        return float(self.params.get("rgb_shift", 0.0))


PRESETS: dict[str, Preset] = {
    "smooth": Preset(
        name="smooth",
        description="smooth velocity + zoom halus, cocok untuk edit santai",
        params={"velocity": 1.0, "smooth": 0.6, "zoom": 1.04, "shake": 0.0,
                "blur": 0.0, "glow": 0.15, "rgb_shift": 0.0},
        beat_every=4,
        transition="dissolve",
    ),
    "velocity": Preset(
        name="velocity",
        description="velocity edit: speed ramp di tiap beat, shake ringan",
        params={"velocity": 1.6, "smooth": 0.2, "zoom": 1.10, "shake": 0.25,
                "blur": 0.2, "glow": 0.2, "rgb_shift": 0.05},
        beat_every=2,
        transition="whip",
    ),
    "twixtor": Preset(
        name="twixtor",
        description="twixtor style: slow-mo halus + glow, beat jarang",
        params={"velocity": 0.75, "smooth": 0.9, "zoom": 1.06, "shake": 0.0,
                "blur": 0.35, "glow": 0.35, "rgb_shift": 0.0},
        beat_every=8,
        transition="dissolve",
    ),
    "shake": Preset(
        name="shake",
        description="hard shake + RGB split, buat beat drop",
        params={"velocity": 1.3, "smooth": 0.1, "zoom": 1.12, "shake": 0.6,
                "blur": 0.15, "glow": 0.25, "rgb_shift": 0.15},
        beat_every=1,
        transition="cut",
    ),
    "glow": Preset(
        name="glow",
        description="aesthetic glow + zoom lembut, beat sedang",
        params={"velocity": 1.05, "smooth": 0.7, "zoom": 1.08, "shake": 0.0,
                "blur": 0.1, "glow": 0.5, "rgb_shift": 0.02},
        beat_every=4,
        transition="dissolve",
    ),
    "glitch": Preset(
        name="glitch",
        description="glitch cut cepat, RGB shift kuat",
        params={"velocity": 1.5, "smooth": 0.0, "zoom": 1.15, "shake": 0.4,
                "blur": 0.1, "glow": 0.1, "rgb_shift": 0.3},
        beat_every=1,
        transition="cut",
    ),
}


def get_preset(name: str) -> Preset:
    if name not in PRESETS:
        raise KeyError(f"Preset '{name}' tidak ada. Pilihan: {', '.join(sorted(PRESETS))}")
    return PRESETS[name]
