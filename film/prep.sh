#!/bin/zsh
# Turns every shot into 60 fps frames. Clips: reframed, warmed a little. Usage: prep.sh name start seconds
cd "${0:a:h}"
if [ "$1" = 3d ]; then
  for d in pour end; do rm -rf public/${d}60; mkdir -p public/${d}60; ffmpeg -y -loglevel error -framerate 24 -i public/$d/%04d.jpg -vf "minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=1920:1080:flags=lanczos" -start_number 0 -q:v 2 public/${d}60/%04d.jpg; echo $d $(ls public/${d}60 | wc -l); done
else
  o=public/c_$1; rm -rf $o; mkdir -p $o
  ffmpeg -y -loglevel error -ss $2 -t $3 -i public/dadi/${4:-$1}.mp4 -vf "crop=iw*0.875:ih*0.875:0:0,minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=1920:1080:flags=lanczos,eq=contrast=1.10:saturation=1.18:brightness=0.01,colorbalance=rs=.035:rm=.02:bs=-.04:bm=-.02,unsharp=5:5:0.35" -start_number 0 -q:v 3 $o/%04d.jpg
  echo $1 $(ls $o | wc -l)
fi
