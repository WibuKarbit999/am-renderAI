"""Render engine: bangun segmen clip dengan filter FFmpeg lalu gabung via xfade."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from audio.analysis import AudioInfo, analyze_audio, grid_cuts
from core.cdn import resolve_input
from .presets import Preset

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
DEFAULT_TRANSITION_SEC = 0.3


class RenderError(RuntimeError):
    pass


def _run(cmd: list[str], dry: bool = False) -> str:
    if dry:
        return " ".join(cmd)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RenderError(
            f"ffmpeg gagal ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-2000:]}"
        )
    return proc.stdout


def probe_duration(path: str | Path) -> float:
    cmd = [
        FFPROBE, "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(path),
    ]
    out = _run(cmd)
    try:
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return 0.0


class Renderer:
    def __init__(self, width: int = 1080, height: int = 1920, fps: int = 30):
        self.width = _even(width)
        self.height = _even(height)
        self.fps = int(fps)

    # ---------- public ----------

    def render(self, clips: list[str | Path], audio: str | Path | None, preset: Preset,
               output: str | Path, beat_every: int | None = None,
               transition: str | None = None, dry: bool = False,
               sequence: list[int] | None = None,
               upload: bool = False) -> Path:
        if not clips:
            raise RenderError("Minimal 1 clip dibutuhkan.")
        # Resolusi input: izinkan path lokal & URL CDN
        resolved_clips = []
        temp_files = []
        for c in clips:
            p, is_temp = resolve_input(str(c))
            resolved_clips.append(p)
            if is_temp:
                temp_files.append(p)
        resolved_audio = None
        audio_temp = None
        if audio:
            resolved_audio, is_audio_temp = resolve_input(str(audio))
            if is_audio_temp:
                audio_temp = resolved_audio
        try:
            try:
                info = analyze_audio(resolved_audio) if resolved_audio else None
            except Exception as e:
                raise RenderError(f"Gagal analisis audio: {e}")

            duration = info.duration if info else self._fallback_duration(resolved_clips, preset)
            beats = info.beats if info else []

            every = beat_every if beat_every is not None else preset.beat_every
            trans = transition if transition is not None else preset.transition
            cuts = grid_cuts(duration, every, beats)
            if len(cuts) < 2:
                cuts = [0.0, max(duration, 1.0)]

            output = Path(output)
            output.parent.mkdir(parents=True, exist_ok=True)
            tmp = Path(tempfile.mkdtemp(prefix="amr_"))
            try:
                segments = self._render_segments(resolved_clips, cuts, preset, info, tmp,
                                                 dry=dry, sequence=sequence)
                if dry:
                    return output
                final = self._concat(segments, cuts, trans, resolved_audio, preset, output, tmp)
                if upload:
                    try:
                        from core.cdn import upload_file
                        upload_result = upload_file(final)
                        print(f"CDN URL: {upload_result.path}")
                    except Exception as e:
                        print(f"Peringatan: Gagal upload CDN ({e})")
                return final
            except Exception as e:
                raise RenderError(f"Gagal render: {e}")
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp, ignore_errors=True)
        finally:
            for f in temp_files:
                Path(f).unlink(missing_ok=True)
            if audio_temp:
                Path(audio_temp).unlink(missing_ok=True)

    # ---------- internals ----------

    def _fallback_duration(self, clips: list[Path], preset: Preset) -> float:
        total = 0.0
        for c in clips:
            if Path(c).suffix.lower() in IMAGE_EXT:
                total += 2.0
            else:
                total += max(0.5, probe_duration(c) / max(preset.velocity, 0.1))
        return round(max(total, 1.0), 3)

    def _render_segments(self, clips: list[Path], cuts: list[float], preset: Preset,
                         info: AudioInfo | None, tmp: Path, dry: bool = False,
                         sequence: list[int] | None = None) -> list[Path]:
        seg_paths: list[Path] = []
        td = self._transition_sec(preset)
        n = len(cuts) - 1
        for i in range(n):
            seg_dur = max(0.1, cuts[i + 1] - cuts[i])
            if sequence:
                idx = sequence[i % len(sequence)]
            else:
                idx = i % len(clips)
            if not (0 <= idx < len(clips)):
                raise RenderError(
                    f"Sequence index {idx + 1} di luar jumlah clip ({len(clips)})"
                )
            clip = clips[idx]
            out = tmp / f"seg_{i:04d}.mp4"
            cmd = self._segment_cmd(clip, out, seg_dur + td, preset, info, i)
            if dry:
                _run(cmd, dry=True)
            else:
                _run(cmd)
            seg_paths.append(out)
        return seg_paths

    def _transition_sec(self, preset: Preset) -> float:
        if preset.transition == "cut":
            return 0.0
        return DEFAULT_TRANSITION_SEC

    def _segment_cmd(self, clip: Path, out: Path, dur: float, preset: Preset,
                     info: AudioInfo | None, index: int) -> list[str]:
        W, H = self.width, self.height
        is_img = clip.suffix.lower() in IMAGE_EXT
        zoom = max(1.0, preset.zoom)
        work_w, work_h = _even(W * zoom), _even(H * zoom)
        vf = [
            f"scale={work_w}:{work_h}:force_original_aspect_ratio=increase",
            f"crop={work_w}:{work_h}",
            f"fps={self.fps}",
        ]
        if preset.shake > 0:
            amp = preset.shake * 18.0
            vf.append(
                f"crop={W}:{H}:"
                f"x='(iw-ow)/2+sin(n*1.9+{index})*{amp:.2f}':"
                f"y='(ih-oh)/2+cos(n*2.3+{index})*{amp:.2f}'"
            )
        else:
            vf.append(f"crop={W}:{H}")

        if preset.rgb_shift > 0:
            px = int(round(preset.rgb_shift * 12))
            vf.append(f"rgbashift=rh={px}:bh=-{px}")

        if preset.blur > 0:
            vf.append(f"gblur=sigma={preset.blur * 6:.2f}")

        vf.append("eq=saturation=1.08:contrast=1.03")

        speed = max(0.1, preset.velocity)
        if is_img:
            vf.append("setpts=PTS-STARTPTS")
        else:
            vf.append(f"setpts=PTS/{speed:.3f}")

        if preset.glow > 0:
            fg = (
                "[0:v]" + ",".join(vf) + "[v0];"
                "[v0]split[va][vb];"
                "[vb]gblur=sigma=6.0[vg];"
                f"[va][vg]blend=all_mode=screen:all_opacity={preset.glow:.2f}[vout]"
            )
            out_label = "[vout]"
        else:
            fg = "[0:v]" + ",".join(vf) + "[v]"
            out_label = "[v]"

        cmd = [FFMPEG, "-v", "error", "-y"]
        if is_img:
            cmd += ["-loop", "1", "-t", f"{dur:.4f}", "-i", str(clip)]
        else:
            cmd += ["-stream_loop", "-1", "-t", f"{dur * speed:.4f}", "-i", str(clip)]
        cmd += [
            "-filter_complex", fg, "-map", out_label, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-t", f"{dur:.4f}", str(out),
        ]
        return cmd

    def _concat(self, segments: list[Path], cuts: list[float], transition: str,
                audio: Path | None, preset: Preset, output: Path, tmp: Path) -> Path:
        td = self._transition_sec(preset) if transition != "cut" else 0.0
        n = len(segments)
        seg_durs = [max(0.1, cuts[i + 1] - cuts[i]) + td for i in range(n)]

        cmd = [FFMPEG, "-v", "error", "-y"]
        for s in segments:
            cmd += ["-i", str(s)]
        if audio:
            cmd += ["-i", str(audio)]

        fparts: list[str] = []
        if td > 0 and n > 1:
            cur = "[0:v]"
            offset = seg_durs[0] - td
            for i in range(1, n):
                nxt = f"[x{i}]"
                if transition == "dissolve":
                    kind = "fade"
                elif transition == "whip":
                    kind = "slideleft"
                elif transition == "spin":
                    kind = "circleopen"
                elif transition == "zoom":
                    kind = "zoomblur"
                else:
                    kind = "slideleft"
                fparts.append(
                    f"{cur}[{i}:v]xfade=transition={kind}:duration={td:.3f}:"
                    f"offset={max(offset, 0.01):.3f}{nxt}"
                )
                cur = nxt
                offset += seg_durs[i] - td
            vcat = cur
        else:
            fparts.append(
                "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vcat]"
            )
            vcat = "[vcat]"

        total = sum(seg_durs) - td * (n - 1)
        cmd += ["-filter_complex", ";".join(fparts), "-map", vcat]
        if audio:
            cmd += ["-map", f"{n}:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += [
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-r", str(self.fps), "-t", f"{total:.3f}",
            "-movflags", "+faststart", str(output),
        ]
        _run(cmd)
        if not output.exists() or output.stat().st_size == 0:
            raise RenderError(f"Output kosong/tidak terbentuk: {output}")
        return output


def _even(v: float) -> int:
    n = int(round(v))
    return n if n % 2 == 0 else n + 1
