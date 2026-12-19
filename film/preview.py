"""Preview public folder: missing 3D frames borrow the nearest finished one."""
import os, pathlib, shutil, sys
o = pathlib.Path(sys.argv[1]); shutil.rmtree(o, ignore_errors=True); o.mkdir(parents=True)
shutil.copytree("public/vo", o/"vo")
if os.path.exists("public/score.wav"): shutil.copy("public/score.wav", o)
for d, n in (("pour", 336), ("end", 120)):
    have = sorted(int(p.stem) for p in pathlib.Path("public", d).glob("*.jpg"))[:-1]; (o/d).mkdir()
    for i in range(n): shutil.copy(f"public/{d}/{min(have, key=lambda h: abs(h-i)):04d}.jpg", o/d/f"{i:04d}.jpg")
