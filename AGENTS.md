# AGENTS.md - am-renderAI

Panduan untuk AI agent (opencode, claude, cursor, dll) yang memakai repo ini.

## Tujuan
Repo ini merender video bergaya Alight Motion dari preset XML + audio.
Agent tugas: baca permintaan user -> pilih/buat preset -> render -> kasih file output.

## Perintah utama
```bash
# lihat preset tersedia
python3 cli/amr.py list

# render: clip(s) + audio + preset + output
python3 cli/amr.py render clip1.mp4 clip2.png -p velocity -a musik.mp3 -o output/out.mp4

# opsi: --width --height --fps (default ikut preset: 1080x1920 30fps)
# preset: smooth | velocity | twixtor | shake | glow | glitch | awakening
#         (nama file XML di presets/)
# --sequence 1,1,2,2 -> urutan clip per segmen (index 1-based)
# --upload -> upload hasil render ke CDN

# analisis audio + rekomendasi jumlah gambar/preset (tanpa render)
python3 cli/amr.py analyze musik.mp3 --xml

# auto: analisis audio -> buat preset khusus -> render
# (clip bisa gambar dan/atau video; bisa juga URL CDN)
python3 cli/amr.py auto img1.jpg img2.jpg -a musik.mp3 --upload -o output/auto.mp4
```

## Alur kerja agent
1. Tanya user: gaya (smooth/velocity/twixtor/shake/glow/glitch), durasi, resolusi, audio.
2. Pilih preset bawaan yang cocok, ATAU buat XML baru di `presets/` memakai format di bawah.
3. Render dengan `python3 cli/amr.py render ...`.
4. Verifikasi output ada + durasi benar (`ffprobe -show_entries format=duration`).
5. Kasih path output ke user.

## Format preset XML
```xml
<am-preset name="nama" width="1080" height="1920" fps="30">
  <effect type="velocity" amount="1.6" smooth="0.2"/>
  <effect type="zoom" amount="1.10" keyframes="0:1.0;0.5:1.10;1:1.02"/>
  <effect type="shake" amount="0.25"/>
  <effect type="blur" amount="0.20"/>
  <effect type="glow" amount="0.20"/>
  <effect type="rgb_shift" amount="0.05"/>
  <beat every="2" offset="0" transition="whip" cut="beat"/>
</am-preset>
```
- `keyframes="t:v;..."`, `t` = 0..1 normal dalam clip.
- `<beat every="N">` = potong tiap N beat. `transition` = `dissolve|whip|cut`.
- Parser toleran: elemen asli Alight Motion yang tidak dikenal diabaikan.
- Nilai efek: velocity 0.5-2.0, zoom 1.0-1.3, shake 0-1, blur 0-1, glow 0-1, rgb_shift 0-0.5.

## Struktur kode
- `core/xml_parser.py` -> `parse_xml(path)`, `load_presets(folder)`
- `audio/analysis.py` -> `analyze_audio(path)` -> tempo, beats, onsets, duration
- `render/presets.py` -> preset built-in
- `render/preset_loader.py` -> `all_presets()`, `get_preset(name)`
- `render/engine.py` -> `Renderer(w,h,fps).render(clips, audio, preset, output)`

## Batasan
- Keyframe interpolasi linear saja; curve belum dipakai penuh.
- `whip` transition = `slideleft` di ffmpeg.
- Audio otomatis trim/pad ke durasi render.
- Butuh `ffmpeg`, `ffprobe`, `numpy`, `Pillow`.

## Tes
```bash
python3 -m unittest discover -s tests -v
```

## Jangan
- Jangan ubah struktur XML parser tanpa update tests.
- Jangan render tanpa audio kalau user minta beat-sync.
- Jangan pakai preset di luar daftar tanpa buat XML dulu.
