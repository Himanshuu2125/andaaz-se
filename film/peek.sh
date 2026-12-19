#!/bin/zsh
# peek.sh <scratch> <cols> t1 t2 ... : contact sheet at given seconds
cd "${0:a:h}"; S=$1; c=$2; shift 2
npx remotion bundle src/index.jsx --out-dir $S/bundle2 --public-dir $S/pub2 2>&1 | grep -iE 'error'
rm -rf $S/pk; mkdir $S/pk; i=0
for t in $@; do n=$(printf %05d $((t*60))); npx remotion still $S/bundle2 Film $S/pk/$n.jpg --frame=$((10#$n)) --scale=0.5 2>&1 | grep -iE 'error' | head -2 & i=$((i+1)); [ $((i%5)) = 0 ] && wait; done; wait
ffmpeg -y -v error -pattern_type glob -i "$S/pk/*.jpg" -vf "scale=640:-1,tile=${c}x$(((${#@}+c-1)/c)):padding=4" -frames:v 1 $S/peek.jpg
