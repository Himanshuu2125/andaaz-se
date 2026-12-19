#!/bin/zsh
# Cuts and shapes the version 3 voices
cd "${0:a:h}"; S=public/cast/Sulafat.wav
N="highpass=f=75,equalizer=f=220:t=q:w=1:g=1.8,equalizer=f=3400:t=q:w=1.2:g=1.5,deesser=i=0.25,acompressor=threshold=-21dB:ratio=2.6:attack=8:release=120,loudnorm=I=-16:TP=-2,aresample=48000"
n() { ffmpeg -nostdin -y -v error -ss $2 -to $3 -i $S -af "$N,afade=t=in:d=0.02" public/vo3/$1.wav }
n n1 0.70 4.25; n n2 4.60 10.08; n n3 10.42 14.72; n n4 14.92 19.80; n n5 20.10 27.72; n n6 27.88 35.42; n n7 36.08 40.85
# the new opening lines, cut in two so the picture can change with them
S=public/cast/o_f1.wav; n o1 0 4.42; n o2 4.62 7.29
for f in public/vo3/*.wav; do echo ${f:t:r} $(ffprobe -v error -show_entries format=duration -of csv=p=0 $f); done
