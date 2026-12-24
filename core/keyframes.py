"""Alias modul keyframes; implementasi utama ada di core.xml_parser.Keyframe."""
from __future__ import annotations

from .xml_parser import Keyframe

__all__ = ["Keyframe", "ease", "interpolate"]

# Kurva easing yang didukung. Semua menerima f di 0..1 dan mengembalikan 0..1.
_EASINGS = {
    "linear": lambda f: f,
    "easein": lambda f: f * f,
    "easeout": lambda f: 1.0 - (1.0 - f) ** 2,
    "easeinout": lambda f: 2 * f * f if f < 0.5 else 1 - (-2 * f + 2) ** 2 / 2,
    "easeinoutcubic": lambda f: (
        4 * f ** 3 if f < 0.5 else 1 - (-2 * f + 2) ** 3 / 2
    ),
    "smooth": lambda f: f * f * (3 - 2 * f),
}


def ease(curve: str | None, f: float) -> float:
    """Terapkan kurva easing pada progres f (0..1). Kurva tak dikenal -> linear."""
    f = min(max(f, 0.0), 1.0)
    fn = _EASINGS.get((curve or "linear").lower().replace("-", "").replace("_", ""))
    if fn is None:
        return f
    return fn(f)


def interpolate(kfs: list[Keyframe], t_norm: float, base: float = 0.0) -> float:
    """Interpolasi keyframe pada waktu normal 0..1 memakai kurva easing tiap keyframe."""
    if not kfs:
        return base
    t_norm = min(max(t_norm, 0.0), 1.0)
    if t_norm <= kfs[0].t:
        return kfs[0].v
    if t_norm >= kfs[-1].t:
        return kfs[-1].v
    for a, b in zip(kfs, kfs[1:]):
        if a.t <= t_norm <= b.t:
            f = 0.0 if b.t == a.t else (t_norm - a.t) / (b.t - a.t)
            # kurva milik keyframe tujuan (segmen a->b)
            f = ease(b.curve, f)
            return a.v + (b.v - a.v) * f
    return base
