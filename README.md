# am-renderAI

Render video bergaya Alight Motion dari preset XML + sinkronisasi audio (beat).
Parser XML preset, analisis beat/onset/tempo, dan render engine FFmpeg semuanya
ada di sini sehingga AI bisa "belajar" dari preset lalu merender video sesuai
permintaan user.

## Fitur

- Preset XML ala Alight Motion (`presets/*.xml`) + preset built-in
  (`smooth`, `velocity`, `twixtor`, `shake`, `glow`, `glitch`).
- Analisis audio: beat, onset, tempo (BPM), energi RMS (numpy + ffmpeg, tanpa librosa).
- Beat-sync cut: tiap N beat otomatis jadi titik potong.
- Efek: velocity (speed ramp), zoom/shake, blur, glow, RGB shift, transisi
  (dissolve / whip / cut) via xfade.
- CLI: `amr render`, `amr list`, `amr analyze <audio>`, `amr auto <gambar/video...> -a <audio>`.
- `amr auto` menganalisis audio (tempo, energi, onset), merekomendasikan jumlah
  gambar ideal, membuat preset XML khusus audio di `presets/`, lalu merender.
- Tes: `python3 -m unittest discover -s tests -v`.

## Setup

```bash
pip3 install --break-system-packages -r requirements.txt   # numpy + Pillow
# ffmpeg + ffprobe harus sudah ada di PATH
```

## Pakai

```bash
python3 cli/amr.py list
python3 cli/amr.py render clip1.mp4 clip2.png -p velocity -a musik.mp3 -o output/out.mp4
```

Opsi render: `-p` preset, `-a` audio, `--width`, `--height`, `--fps`, `-o` output,
`--sequence "1,1,2,2"` (urutan clip per segmen, 1-based), `--upload` (upload hasil ke CDN).
`--width/--height/--fps` default mengikuti preset.

## Format preset XML

```xml
<am-preset name="velocity" width="1080" height="1920" fps="30">
  <effect type="velocity" amount="1.6" smooth="0.2"/>
  <effect type="zoom" amount="1.10" keyframes="0:1.0;0.5:1.10;1:1.02"/>
  <effect type="shake" amount="0.25"/>
  <effect type="blur" amount="0.20"/>
  <effect type="glow" amount="0.20"/>
  <effect type="rgb_shift" amount="0.05"/>
  <beat every="2" offset="0" transition="whip" cut="beat"/>
</am-preset>
```

- `keyframes="t:v;..."` dengan `t` 0..1 (normal dalam clip).
- `<beat every="N">` = potong tiap N beat; `transition` = `dissolve|whip|cut`.
- Parser toleran: elemen project asli Alight Motion yang tidak dikenal diabaikan.

## Struktur

```
am-renderAI/
  cli/amr.py          CLI
  core/xml_parser.py  parser XML preset + keyframe
  core/timeline.py    timeline / clip / track / effect
  audio/analysis.py   beat, onset, tempo, energi
  render/presets.py   preset built-in
  render/preset_loader.py  gabung built-in + XML
  render/engine.py    render FFmpeg (segment + xfade + audio)
  presets/*.xml       contoh preset (velocity, smooth, twixtor, shake, glow, glitch)
  tests/              unittest
  assets/             contoh clip + audio
  output/             hasil render
```

## Batasan

- Keyframe hanya interpolasi linear; curve `easeInOut`/`easeOut` belum dipakai penuh.
- Transition `whip` memakai `slideleft` sebagai pendekatan.
- Audio pipeline: trim/pad otomatis mengikuti durasi render (`-shortest`).
