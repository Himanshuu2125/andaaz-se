#!/bin/zsh
# Both 3D shots. Safe to stop and start again: finished frames are skipped.
cd "${0:a:h}/.."
blender -b -P blender/katori.py -- pour 0 335 public/pour 12 24 85
blender -b -P blender/katori.py -- end 0 119 public/end 12 24 85
blender -b -P blender/katori.py -- pour 0 335 public/pour 1 24 85
blender -b -P blender/katori.py -- end 0 119 public/end 1 24 85
