#!/usr/bin/env python3
"""am-renderAI: render video ala Alight Motion dari preset XML + audio beat sync."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.cdn import is_url, resolve_input
from audio.analysis import analyze_audio
from render.auto_preset import (
    build_preset_xml,
    build_sequence,
    preset_params,
    recommended_images,
)
from render.engine import Renderer
from render.preset_loader import all_presets, get_preset

PRESET_DIR = Path(__file__).resolve().parent.parent / "presets"


def parse_sequence(text: str | None) -> list[int] | None:
    """'1,1,2,2' -> [0,0,1,1] (index clip 1-based dari user)."""
    if not text:
        return None
    try:
        seq = [int(x.strip()) - 1 for x in text.split(",") if x.strip()]
    except ValueError as exc:
        raise ValueError(f"Sequence tidak valid: {text!r} (contoh: 1,1,2,2)") from exc
    if not seq or any(i < 0 for i in seq):
        raise ValueError(f"Sequence tidak valid: {text!r} (index mulai dari 1)")
    return seq


def cmd_render(args):
    try:
        preset = get_preset(args.preset)
        audio_path = Path(args.audio) if args.audio else None
        clips = [Path(c) for c in args.clips]
        if not clips:
            clips = [Path("assets/testcard.mp4")]

        # Validasi file input (URL CDN diunduh nanti oleh Renderer)
        for clip in clips:
            if not is_url(str(clip)) and not clip.exists():
                raise FileNotFoundError(f"Clip tidak ditemukan: {clip}")

        if audio_path and not is_url(str(audio_path)) and not audio_path.exists():
            raise FileNotFoundError(f"Audio tidak ditemukan: {audio_path}")

        width = args.width if args.width is not None else preset.width
        height = args.height if args.height is not None else preset.height
        fps = args.fps if args.fps is not None else preset.fps
        renderer = Renderer(width=width, height=height, fps=fps)
        out = renderer.render(
            clips=clips,
            audio=audio_path,
            preset=preset,
            output=args.out,
            sequence=parse_sequence(args.sequence),
            upload=args.upload,
        )
        print(f"OK rendered -> {out}")

    except FileNotFoundError as e:
        print(f"ERROR: File tidak ditemukan - {e}", file=sys.stderr)
        sys.exit(1)
    except KeyError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Gagal render - {e}", file=sys.stderr)
        sys.exit(1)


def print_plan(info, plan, params, transition):
    print(f"Durasi          : {info.duration:.2f}s")
    print(f"Tempo           : {info.tempo:.1f} BPM")
    print(f"Onset / beat    : {len(info.onsets)} / {len(info.beats)}")
    print(f"Intensitas      : {plan['intensity']:.2f} (0 kalem .. 1 agresif)")
    print(f"Segmen          : {plan['segments']} "
          f"(potong tiap {plan['beat_every']} beat, ~{plan['seconds_per_segment']}s/segmen)")
    print(f"Rekomendasi foto: {plan['image_range'][0]}-{plan['image_range'][1]} gambar "
          f"(ideal {plan['ideal_images']} gambar)")
    print("Parameter preset: " + ", ".join(f"{k}={v}" for k, v in params.items()))
    print(f"Transisi        : {transition}")


def cmd_analyze(args):
    try:
        audio_path = Path(args.audio)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio tidak ditemukan: {audio_path}")
        info = analyze_audio(audio_path)
        plan = recommended_images(info)
        params = preset_params(info, plan)
        xml, meta = build_preset_xml(args.name or audio_path.stem, info,
                                     args.width, args.height, args.fps)
        print_plan(info, plan, params, meta["transition"])
        if args.xml:
            print("\n" + xml)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Gagal analisis - {e}", file=sys.stderr)
        sys.exit(1)


def cmd_auto(args):
    tmp_audio = None
    try:
        audio_arg = str(args.audio)
        if is_url(audio_arg):
            audio_path, is_temp = resolve_input(audio_arg)
            if is_temp:
                tmp_audio = audio_path
        else:
            audio_path = Path(audio_arg)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio tidak ditemukan: {audio_arg}")

        clips = [Path(c) for c in args.clips]
        if not clips:
            raise FileNotFoundError("Minimal 1 clip/gambar dibutuhkan.")
        for clip in clips:
            if not is_url(str(clip)) and not clip.exists():
                raise FileNotFoundError(f"Clip tidak ditemukan: {clip}")

        info = analyze_audio(audio_path)
        plan = recommended_images(info)
        name = args.name or "auto_" + re.sub(
            r"[^a-zA-Z0-9_]+", "_", audio_path.stem
        ).strip("_")
        params = preset_params(info, plan)
        xml, meta = build_preset_xml(name, info,
                                     args.width or 1080, args.height or 1920,
                                     args.fps or 30)
        PRESET_DIR.mkdir(parents=True, exist_ok=True)
        preset_path = PRESET_DIR / f"{name}.xml"
        preset_path.write_text(xml, encoding="utf-8")

        print_plan(info, plan, params, meta["transition"])
        print(f"Preset XML      : {preset_path}")
        print(f"Jumlah gambar   : {len(clips)} diberikan, ideal {plan['ideal_images']}")

        if args.sequence:
            seq = parse_sequence(args.sequence)
        else:
            seq = build_sequence(len(clips), plan["segments"])
        print("Sequence (1-based): " + ",".join(str(i + 1) for i in seq))

        preset = get_preset(name)
        renderer = Renderer(
            width=args.width or preset.width,
            height=args.height or preset.height,
            fps=args.fps or preset.fps,
        )
        out = renderer.render(
            clips=clips, audio=audio_path, preset=preset,
            output=args.out, sequence=seq, upload=args.upload,
        )
        print(f"OK rendered -> {out}")
    except FileNotFoundError as e:
        print(f"ERROR: File tidak ditemukan - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Gagal auto render - {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        if tmp_audio:
            Path(tmp_audio).unlink(missing_ok=True)


def cmd_list(args):
    for name, p in all_presets().items():
        print(f"{name:16s} {p.description}")


def main(argv=None):
    import argparse
    try:
        ap = argparse.ArgumentParser(prog="amr", description="am-renderAI renderer")
        sub = ap.add_subparsers(dest="cmd", required=True)

        r = sub.add_parser("render", help="render video")
        r.add_argument("clips", nargs="*", help="input clips/images")
        r.add_argument("-p", "--preset", default="smooth", help="preset name (see: amr list)")
        r.add_argument("-a", "--audio", default=None, help="audio file for beat sync")
        r.add_argument("-o", "--out", default="output/out.mp4")
        r.add_argument("--width", type=int, default=None,
                       help="default: width preset (1080)")
        r.add_argument("--height", type=int, default=None,
                       help="default: height preset (1920)")
        r.add_argument("--fps", type=int, default=None,
                       help="default: fps preset (30)")
        r.add_argument("--sequence", default=None,
                       help="urutan clip per segmen (1-based), mis. 1,1,2,2,2,2,1")
        r.add_argument("--upload", action="store_true", default=False,
                       help="Upload hasil render ke CDN dan tampilkan URL")
        r.set_defaults(func=cmd_render)

        l = sub.add_parser("list", help="list presets")
        l.set_defaults(func=cmd_list)

        a = sub.add_parser("analyze", help="analisis audio + rekomendasi preset")
        a.add_argument("audio", help="file audio")
        a.add_argument("--name", default=None)
        a.add_argument("--width", type=int, default=1080)
        a.add_argument("--height", type=int, default=1920)
        a.add_argument("--fps", type=int, default=30)
        a.add_argument("--xml", action="store_true", help="tampilkan XML preset")
        a.set_defaults(func=cmd_analyze)

        au = sub.add_parser("auto", help="analisis audio, buat preset khusus, lalu render")
        au.add_argument("clips", nargs="*", help="gambar / video (boleh lebih dari satu)")
        au.add_argument("-a", "--audio", required=True, help="audio file / URL")
        au.add_argument("--name", default=None, help="nama preset (default auto_<nama audio>)")
        au.add_argument("-o", "--out", default="output/auto.mp4")
        au.add_argument("--width", type=int, default=None)
        au.add_argument("--height", type=int, default=None)
        au.add_argument("--fps", type=int, default=None)
        au.add_argument("--sequence", default=None,
                        help="override urutan clip per segmen (1-based)")
        au.add_argument("--upload", action="store_true", default=False,
                        help="upload hasil ke CDN")
        au.set_defaults(func=cmd_auto)

        args = ap.parse_args(argv)
        args.func(args)
        
    except KeyboardInterrupt:
        print("\nERROR: Proses dibatalkan oleh pengguna", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Kesalahan CLI - {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
