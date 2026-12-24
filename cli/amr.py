#!/usr/bin/env python3
"""am-renderAI: render video ala Alight Motion dari preset XML + audio beat sync."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.xml_parser import AMProject, parse_xml
from core.timeline import Timeline, Clip, Effect, Track
from core.keyframes import Keyframe
from audio.analysis import analyze_audio
from render.engine import Renderer
from render.presets import PRESETS


def build_timeline(project: AMProject, audio) -> Timeline:
    fps = project.fps or audio.fps
    duration = audio.duration
    beats = audio.beats
    return Timeline(fps=fps, width=project.width, height=project.height, duration=duration)


def cmd_render(args):
    try:
        preset = PRESETS.get(args.preset, PRESETS["smooth"])
        audio_path = Path(args.audio) if args.audio else None
        clips = [Path(c) for c in args.clips]
        if not clips:
            clips = [Path("assets/testcard.mp4")]
            
        # Validasi file input
        for clip in clips:
            if not clip.exists():
                raise FileNotFoundError(f"Clip tidak ditemukan: {clip}")
                
        if audio_path and not audio_path.exists():
            raise FileNotFoundError(f"Audio tidak ditemukan: {audio_path}")
        
        renderer = Renderer(width=args.width, height=args.height, fps=args.fps)
        out = renderer.render(clips=clips, audio=audio_path, preset=preset, output=args.out)
        print(f"OK rendered -> {out}")
        
    except FileNotFoundError as e:
        print(f"ERROR: File tidak ditemukan - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Gagal render - {e}", file=sys.stderr)
        sys.exit(1)


def cmd_list(args):
    for name, p in PRESETS.items():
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
        r.add_argument("--width", type=int, default=1080)
        r.add_argument("--height", type=int, default=1920)
        r.add_argument("--fps", type=int, default=30)
        r.add_argument("--upload", action="store_true", default=False,
                       help="Upload hasil render ke CDN dan tampilkan URL")
        r.set_defaults(func=cmd_render)

        l = sub.add_parser("list", help="list presets")
        l.set_defaults(func=cmd_list)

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
