# Test results — ASTRAL AGE

Verified 2026-12-10 after the final `python3 generate.py` run
(8 shots painted, 720 frames at 15 fps, score synthesized, sheet cut with
the brief's exact ffmpeg commands; still-*.png intermediates removed).

## Video (ffprobe)

```
codec_name=h264  codec_type=video  width=720  height=1280  r_frame_rate=15/1
codec_name=aac   codec_type=audio
duration=48.000000  size=10975265
```

- Vertical 720×1280, H.264 + AAC sound track, 48.0 s (brief: 30–90 s),
  10,975,265 bytes (under the 100 MiB cap).
- sha256 `ac3c63499f21f2f0b82baacb844a3962c88f617367e49e433d4ceaa24da403f7`

## Stills sheet

- `keyframes.jpg`: JPEG 1004×886, 281,823 bytes (gate: ≤1024×1024, ≤1 MiB).
- sha256 `14b043c957b68d0bbf4aaae564c4657af534d9d05d1ba24d888a3e37fe780bc9`
- Sample times 3/9/15/21/27/33/39/45 s = mid-shot of each 6 s shot; every
  still is a frame of a shot that plays for 6 s, with slow zoom, rising
  star-dust, and 0.8 s crossfades between shots.
- Visually inspected: all 8 stills bright and readable, titles/captions
  legible, traveller (broken gold crescent halo, indigo cloak, teal scarf,
  orb staff) consistent from shot 1 to the face reveal in shot 8.

## Entrypoint

```
$ MAKEFUN_OUTPUT_DIR=/tmp/astral-out python3 main.py
/tmp/astral-out/entry.png
$ cmp keyframes.jpg /tmp/astral-out/entry.png && echo CMP-IDENTICAL
CMP-IDENTICAL
$ stat -c '%a %s' /tmp/astral-out/entry.png
644 281823
```

`main.py` is standard-library only, validates the JPEG signature, size cap,
and dimensions, then atomically copies with mode 0644 set before rename.

## Package

- `.makefun/owner.json`: 58 bytes.
- SolAPI (gpt-6.1-sol) concept judge: 63/100; its main fix (a distinctive
  character signature) was applied as the broken crescent halo.
