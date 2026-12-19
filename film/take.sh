#!/bin/zsh
# take.sh <name>: move the newest Gemini clip into public/dadi and make a contact sheet
f=$(ls -t ~/Downloads/gemini_generated_video_*.mp4 2>/dev/null | head -1); [ -z "$f" ] && echo "no new clip" && exit 1
d=~/andaaz-se/film/public/dadi/$1.mp4; mv "$f" $d; ffprobe -v error -show_entries stream=width,height:format=duration -of csv=p=0 $d
ffmpeg -y -loglevel error -i $d -vf "fps=0.8,scale=480:-1,tile=4x2" -frames:v 1 $2/$1.jpg
