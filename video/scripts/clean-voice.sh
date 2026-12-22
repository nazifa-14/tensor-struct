#!/bin/sh
# Denoises and levels the voiceover takes: assets/voice/raw/voN.m4a -> assets/voice/voN.wav (48 kHz mono, -16 LUFS, peak <= -1.5 dB)
F=${FFMPEG:-ffmpeg}
CLEAN="pan=mono|c0=0.5*c0+0.5*c1,highpass=f=80,lowpass=f=14000,afftdn=nr=22:nf=-50:tn=1,agate=threshold=0.012:ratio=6:attack=4:release=220:range=0.03"
for i in 1 2 3 4 5 6; do
  in=assets/voice/raw/vo$i.m4a
  lufs=$($F -hide_banner -nostats -i "$in" -af "$CLEAN,ebur128" -f null - 2>&1 | awk '/Summary/{s=1} s&&/I:/{print $2; exit}')
  gain=$(awk -v l="$lufs" 'BEGIN{printf "%.2f", -16 - l}')
  $F -v error -y -i "$in" -af "$CLEAN,volume=${gain}dB,alimiter=limit=0.84:level=false" -ar 48000 -ac 1 assets/voice/vo$i.wav
  echo "vo$i: $lufs LUFS -> gain ${gain} dB"
done
