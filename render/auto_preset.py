"""Analisis audio -> rekomendasi jumlah gambar -> preset XML khusus audio.

Alur:
    info = analyze_audio(path)
    plan = build_plan(info)
    xml = build_preset_xml("nama", info, plan)
"""
from __future__ import annotations

import math
from typing import Any

from audio.analysis import AudioInfo, grid_cuts


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def intensity(info: AudioInfo) -> float:
    """Skor 0..1 seberapa 'keras/cepat' audio (tempo + energi + kerapatan onset)."""
    tempo_norm = _clamp((info.tempo - 60.0) / 120.0, 0.0, 1.0)
    rms = info.rms
    if rms is not None and rms.size and float(rms.max()) > 0:
        energy_norm = _clamp(float(rms.mean() / rms.max()), 0.0, 1.0)
    else:
        energy_norm = 0.5
    onset_density = len(info.onsets) / info.duration if info.duration > 0 else 0.0
    onset_norm = _clamp(onset_density / 3.0, 0.0, 1.0)
    return round(0.45 * tempo_norm + 0.35 * energy_norm + 0.20 * onset_norm, 3)


def beat_every_for(info: AudioInfo, score: float) -> int:
    if info.tempo >= 145 or score >= 0.75:
        return 2
    if info.tempo <= 90 or score <= 0.25:
        return 8
    return 4


def recommended_images(info: AudioInfo, every: int | None = None) -> dict[str, Any]:
    """Berapa gambar yang ideal untuk durasi & struktur audio ini."""
    score = intensity(info)
    every = every or beat_every_for(info, score)
    cuts = grid_cuts(info.duration, every, info.beats)
    segments = max(1, len(cuts) - 1)
    ideal = int(round(info.duration / 3.5))
    ideal = int(_clamp(ideal, 1, segments))
    lo = max(1, ideal - 1)
    hi = min(segments, ideal + 1)
    return {
        "intensity": score,
        "beat_every": every,
        "segments": segments,
        "seconds_per_segment": round(info.duration / segments, 2),
        "ideal_images": ideal,
        "image_range": [lo, hi],
    }


def preset_params(info: AudioInfo, plan: dict[str, Any] | None = None) -> dict[str, Any]:
    """Turunkan parameter efek dari skor intensitas audio."""
    plan = plan or recommended_images(info)
    s = plan["intensity"]
    return {
        "velocity": round(1.0 + 0.55 * s, 2),
        "smooth": round(0.65 - 0.45 * s, 2),
        "zoom": round(1.03 + 0.12 * s, 3),
        "shake": round(max(0.0, (s - 0.12) * 0.75), 2),
        "blur": round(0.05 + 0.22 * s, 2),
        "glow": round(0.12 + 0.38 * s, 2),
        "rgb_shift": round(max(0.0, (s - 0.25) * 0.30), 2),
    }


def transition_for(info: AudioInfo, plan: dict[str, Any]) -> str:
    s = plan["intensity"]
    if s >= 0.65:
        return "cut"
    if s >= 0.30:
        return "whip"
    return "dissolve"


def build_preset_xml(name: str, info: AudioInfo, width: int = 1080,
                     height: int = 1920, fps: int = 30) -> tuple[str, dict[str, Any]]:
    plan = recommended_images(info)
    p = preset_params(info, plan)
    transition = transition_for(info, plan)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dibuat otomatis dari audio: {info.duration:.1f}s, {info.tempo:.1f} BPM,
     {info.onsets and len(info.onsets) or 0} onset, intensitas {plan['intensity']:.2f}. -->
<am-preset name="{name}" width="{width}" height="{height}" fps="{fps}">
  <effect type="velocity" amount="{p['velocity']}" smooth="{p['smooth']}"/>
  <effect type="zoom" amount="{p['zoom']}" keyframes="0:1.0;0.5:{p['zoom']};1:1.0"/>
  <effect type="shake" amount="{p['shake']}"/>
  <effect type="blur" amount="{p['blur']}"/>
  <effect type="glow" amount="{p['glow']}"/>
  <effect type="rgb_shift" amount="{p['rgb_shift']}"/>
  <beat every="{plan['beat_every']}" offset="0" transition="{transition}" cut="beat"/>
</am-preset>
"""
    return xml, {"params": p, "transition": transition, "plan": plan}


def build_sequence(clips_count: int, segments: int) -> list[int]:
    """Bagi segmen ke tiap clip secara berurutan & merata (0-based)."""
    if clips_count <= 0:
        return []
    if clips_count == 1:
        return [0] * segments
    base, extra = divmod(segments, clips_count)
    seq: list[int] = []
    for c in range(clips_count):
        n = base + (1 if c < extra else 0)
        seq.extend([c] * n)
    return seq[:segments]
