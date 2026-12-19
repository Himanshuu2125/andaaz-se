import sys, json, base64, subprocess, urllib.request
from tts import K, B
f, q = sys.argv[1], open(sys.argv[2]).read()
subprocess.run(["ffmpeg","-y","-v","error","-i",f,"-vf","scale=1280:-2,fps=30","-crf","27","-c:a","aac","-b:a","128k","out/rev.mp4"])
v = base64.b64encode(open("out/rev.mp4","rb").read()).decode()
for m in sys.argv[3:]:
    try:
        b = {"model": m, "input": [{"type":"video","data":v,"mime_type":"video/mp4","processing":{"type":"static","fps":3}},{"type":"text","text":q}]}
        r = urllib.request.Request(B+"interactions", data=json.dumps(b).encode(), headers={"x-goog-api-key":K,"Content-Type":"application/json"})
        d = json.load(urllib.request.urlopen(r, timeout=280)); print("=====", m); print("\n".join(c.get("text","") for s in d["steps"] for c in (s.get("content") or []) if c.get("text")))
    except Exception as e: print("=====", m, e, getattr(e,"read",lambda:b"")()[:300])
