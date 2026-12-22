# REVIEW — Tensor-Struct voiced cut (96.2 s, 1920×1080, 30 fps)

Source: `message.txt` "Global Demo Video — Hook-Driven Cinematic Cut" plus the person's six voiceover takes (`Home` … `Home 6`).
Output: `renders/tensor-struct-voiced.mp4`. Earlier cuts kept: `tensor-struct-hook-cut.mp4` (no voice, 89 s), `tensor-struct-pitch.mp4` (silent).

## Voice
- Takes copied to `assets/voice/raw/vo1–6.m4a`; cleaned by `scripts/clean-voice.sh` into `assets/voice/vo1–6.wav`:
  mono, high-pass 80 Hz, low-pass 14 kHz, FFT denoise (`afftdn`, floor -50 dB, noise tracking), soft gate between phrases
  (-38 dB threshold, -30 dB range), each take levelled to -16 LUFS, limiter at -1.5 dB.
- Measured: the air-noise floor between phrases fell from about -39 dB to about -70 dB at matching gain (≈30 dB less).
- Placement (film s): vo1 0.2 · vo2 12.4 · vo3 25.7 · vo4 36.9 · vo5 50.1 · vo6 84.5. Phrase boundaries came from pause detection
  (no transcription engine is installed); word positions inside a phrase are estimated by length, so beats may sit up to ~0.3 s off.

## Sync: the picture was retimed to the voice
- Scene lengths now follow the takes: hook 12.3, climates 13.3, reveal 11.2, cases 13.2, demo 32.6, finale 13.6 (total 96.2 s, up from 89).
- Beats on words: whips on "Humidity" / "solar exposure" / "insulation"; logo on "Meet Tensor-Struct"; inputs and ANALYZE → SIMULATE →
  OPTIMIZE on "building data / environmental conditions / simulation / optimization"; building names on "a tropical home / a desert
  building / a temperate residence", their factors on "humidity and airflow / roof heat gain, shading / seasonal overheating";
  demo clicks on "dimensions, orientation, materials, roof, windows"; the model changes on each named intervention; typing on
  "set a budget"; the cost × comfort chip on "estimated cost, thermal comfort"; the AC option on "cooling-energy demand"; the four
  closing lines on their words; the end card on "Tensor-Struct", motto words on "understand, simulate, optimize".
- Scene 4 restructured: a quick tour while the buildings are named, then an overview where each opens as its factors are spoken.

## Music
- Same catalog track, now played at 0.9418× (pitch kept) from its start so its pause carries "Different solutions / One intelligent
  framework" and its hit lands on the end-card logo (90.15 s).
- Ducked to 0.16 under the voice (about 12–13 dB below it), 0.5 in the 1.9 s gap before the finale, 0.24 under the motto, 0.55 after.
- Rendered mix: -14.0 LUFS integrated, -1.0 dBFS peak. Measured, not heard.

## Kept warnings
- `first_frame_empty` (the script opens on black), one overlapping effect pair (intended), and short on-screen time for the first two
  building names (the voice names them that fast; they stay on screen dimmed until the pull-back).

## Weakest spots
- Sync inside long phrases is estimated, not transcribed. Installing Parakeet (`hyperframes models install parakeet`) would allow
  word-exact timing.
- 3–5 s facade push is a scale-and-crossfade; 0.3 s screen crossfades in the demo briefly overlay two screens.
