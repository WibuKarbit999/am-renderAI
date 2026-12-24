"""Loader preset: built-in + XML di folder presets/."""
from __future__ import annotations

from pathlib import Path

from core.xml_parser import AMProject, load_presets
from .presets import PRESETS, Preset

_PRESET_DIR = Path(__file__).resolve().parent.parent / "presets"
# Nama parameter kanonik yang dibaca Preset untuk tiap tipe <effect>.
_EFFECT_KEY = {
    "velocity": "velocity",
    "zoom": "zoom",
    "shake": "shake",
    "blur": "blur",
    "glow": "glow",
    "rgb_shift": "rgb_shift",
}


def xml_presets() -> dict[str, AMProject]:
    return load_presets(_PRESET_DIR)


def all_presets() -> dict[str, Preset]:
    """Gabungkan built-in + XML (XML menang bila nama sama)."""
    out = dict(PRESETS)
    for name, proj in xml_presets().items():
        p = out.get(name)
        params: dict = dict(p.params) if p else {}
        for eff in proj.effects:
            key = _EFFECT_KEY.get(eff.type)
            for k, v in eff.params.items():
                if k == "amount" and key:
                    params[key] = v
                elif k not in ("amount", "curve_name"):
                    params[k] = v
        out[name] = Preset(
            name=name,
            description=(p.description if p and p.description else f"XML preset: {name}"),
            width=proj.width or (p.width if p else 1080),
            height=proj.height or (p.height if p else 1920),
            fps=proj.fps or (p.fps if p else 30),
            params=params,
            beat_every=(proj.beat_sync[0].get("every", 4) if proj.beat_sync else (p.beat_every if p else 4)),
            transition=(proj.beat_sync[0].get("transition", "dissolve") if proj.beat_sync else (p.transition if p else "dissolve")),
        )
    return out


def get_preset(name: str) -> Preset:
    presets = all_presets()
    if name not in presets:
        raise KeyError(f"Preset '{name}' tidak ada. Pilihan: {', '.join(sorted(presets))}")
    return presets[name]
