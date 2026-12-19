#!/bin/zsh
# make.sh <track.mp3> <name>: lays a track under the rendered picture
cd "${0:a:h}"; uv run -q --with numpy score2.py $1 out/$2.wav $3 && ffmpeg -y -v error -i out/$2.wav -af "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" out/$2n.wav
ffmpeg -y -v error -i out/v8-silent.mp4 -i out/$2n.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart out/$2.mp4
ffmpeg -hide_banner -i out/$2.mp4 -vn -af ebur128=peak=true -f null - 2>&1 | grep -E '^ +(I|Peak|LRA):'
