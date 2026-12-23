"""Timeline, clip, track, dan efek untuk proyek am-renderAI."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from .keyframes import Keyframe
from .xml_parser import AMProject, EffectSpec


@dataclass
class Effect:
    type: str
    params: dict[str, Any] = field(default_factory=dict)
    keyframes: list[Keyframe] = field(default_factory=list)

    def value_at(self, t_norm: float, param: str) -> float:
        """Interpolasi linear permintaan parameter keyframe pada waktu normal 0..1."""
        if param not in self.params:
            return 0.0
        base = float(self.params[param])
        kfs = self.keyframes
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
                return a.v + (b.v - a.v) * f
        return base


@dataclass
class Clip:
    path: Path
    start: float = 0.0
    duration: float = 0.0
    is_image: bool = False
    src_offset: float = 0.0


@dataclass
class Track:
    clips: list[Clip] = field(default_factory=list)


@dataclass
class Timeline:
    fps: int = 30
    width: int = 1080
    height: int = 1920
    duration: float = 0.0
    tracks: list[Track] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)
    beat_every: int = 4
    beat_offset: float = 0.0
    transition: dict[str, Any] = field(default_factory=dict)
    project: AMProject | None = None

    def load_project(self, proj: AMProject) -> "Timeline":
        self.project = proj
        self.width = proj.width or self.width
        self.height = proj.height or self.height
        self.fps = proj.fps or self.fps
        self.effects = [
            Effect(e.type, dict(e.params), list(e.keyframes)) for e in proj.effects
        ]
        if proj.beat_sync:
            bs = proj.beat_sync[0]
            self.beat_every = int(bs.get("every", 4) or 4)
            self.beat_offset = float(bs.get("offset", 0.0) or 0.0)
            self.transition = dict(bs)
        return self

    def effect(self, etype: str) -> Effect | None:
        for e in self.effects:
            if e.type == etype:
                return e
        return None

    def has_effect(self, etype: str) -> bool:
        return self.effect(etype) is not None
