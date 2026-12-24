"""Parser XML preset Alight Motion style untuk am-renderAI.

Mendukung dua bentuk:
1. Preset file (.xml) dengan root <am-preset> berisi <effect>, <beat>, <canvas>.
2. Project file longgar (root <project>/<scene>/<layer>) - elemen tidak dikenal
   diabaikan supaya file asli Alight Motion tetap bisa dibaca tanpa error.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Keyframe:
    t: float  # 0..1 normalized, atau detik bila unit="s"
    v: float
    curve: str = "linear"

    def __post_init__(self) -> None:
        if not (0.0 <= self.t <= 1.0):
            raise ValueError(f"keyframe t harus 0..1, dapat {self.t}")


@dataclass
class EffectSpec:
    type: str
    params: dict[str, Any] = field(default_factory=dict)
    keyframes: list[Keyframe] = field(default_factory=list)


@dataclass
class AMProject:
    name: str = "untitled"
    width: int = 1080
    height: int = 1920
    fps: int = 30
    beat_sync: list[dict[str, Any]] = field(default_factory=list)
    effects: list[EffectSpec] = field(default_factory=list)
    source: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


_KF_PAIR = re.compile(
    r"^\s*(-?[\d.]+)\s*[:=]\s*(-?[\d.]+)(?:\s*[:=]\s*([A-Za-z_]+))?\s*$"
)


def _parse_keyframes(text: str | None, node: ET.Element | None = None) -> list[Keyframe]:
    kfs: list[Keyframe] = []
    if text:
        for part in re.split(r"[;,\s]+", text.strip()):
            m = _KF_PAIR.match(part)
            if m:
                curve = (m.group(3) or "linear").lower()
                kfs.append(Keyframe(float(m.group(1)), float(m.group(2)), curve))
    if node is not None:
        for ch in node:
            if ch.tag.lower() in ("keyframe", "kf"):
                t = float(ch.get("t", ch.get("time", 0)))
                v = float(ch.get("v", ch.get("value", 0)))
                curve = ch.get("curve", "linear").lower()
                kfs.append(Keyframe(t, v, curve))
    return sorted(kfs, key=lambda k: k.t)


def _num(value: str | None, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    text = str(value).strip().lower()
    mult = 1.0
    if text.endswith("ms"):
        text, mult = text[:-2], 0.001
    elif text.endswith("s"):
        text, mult = text[:-1], 1.0
    elif text.endswith("%"):
        text, mult = text[:-1], 0.01
    try:
        return float(text) * mult
    except ValueError:
        return default


def parse_xml(path: str | Path) -> AMProject:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"XML preset tidak ditemukan: {path}")
    tree = ET.parse(path)
    root = tree.getroot()
    proj = AMProject(name=path.stem, source=str(path))

    # kanvas
    for node in (root, root.find("canvas")):
        if node is not None:
            proj.width = int(_num(node.get("width"), proj.width))
            proj.height = int(_num(node.get("height"), proj.height))
            proj.fps = int(_num(node.get("fps"), proj.fps))
    if root.tag.lower() == "am-preset":
        proj.name = root.get("name", path.stem)

    # efek di level mana pun (toleran terhadap struktur AM)
    for node in root.iter():
        tag = node.tag.lower()
        if tag in ("effect", "fx"):
            etype = node.get("type", node.get("name", "")).lower()
            if not etype:
                continue
            params: dict[str, Any] = {}
            for k, v in node.attrib.items():
                if k in ("type", "name", "keyframes", "curve"):
                    continue
                params[k] = _num(v, None) if _is_num(v) else v
            curve = node.get("curve")
            kfs = _parse_keyframes(node.get("keyframes"), node)
            if curve and not kfs:
                params["curve_name"] = curve
            proj.effects.append(EffectSpec(etype, params, kfs))
        elif tag in ("beat", "beatsync", "beat-sync"):
            proj.beat_sync.append(
                {
                    "every": int(_num(node.get("every", node.get("sync", "4")), 4)),
                    "offset": _num(node.get("offset", "0")),
                    "transition": node.get("transition", "dissolve"),
                    "cut": node.get("cut", "beat"),
                }
            )

    return proj


def _is_num(value: str | None) -> bool:
    try:
        float(str(value).strip().rstrip("s%"))
        return True
    except (TypeError, ValueError):
        return False


def load_presets(folder: str | Path) -> dict[str, AMProject]:
    out: dict[str, AMProject] = {}
    folder = Path(folder)
    if not folder.exists():
        return out
    for p in sorted(folder.glob("*.xml")):
        try:
            proj = parse_xml(p)
            out[proj.name] = proj
        except Exception as exc:  # pragma: no cover - file rusak
            print(f"[warn] gagal baca preset {p}: {exc}")
    return out
